"""Build store.h: the "Offline Store notice" patch group for GTA VI 01.003.001.

Offline, the pause menu's Store page shows empty tiles for 10 s and then the game's "No Network Connection" box. This
group raises that box at once and puts our own text in it (the payload writes /data/vi-lite/store.txt to SN_TEXT).

The idea, the three hook sites, the three code caves and the game hashes they compare against come from lowbit's
Leonida Enhanced Edition (asm/store_notice.asm, patches.h gSN). The sites and call targets were checked against our own
01.003.001 eboot (the three calls and the one-byte Store dot patch). Here the caves are moved into free space of the code
page, and their data (state, button row, text) into the free end of our bss. Game code pages cannot be read by the game
itself, so the data must be in bss.

Usage: VI_GAMES=/path/to/games python3 tools/gen_store.py     (writes ../store.h)
"""
import os, struct, sys
TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
from find import md, new
import capstone

# lowbit's caves as they stand at their old addresses (own block 0xE803100 ...), hex of the final bytes
OLD = {
    'sel': (0xE803100, '81fe6b5c3c6e752c813a8c9841b87524837a0402751e837a08007518448b1ddd304ffc44891d9a000000c7058c00000001000000e9b712a6f4'),
    'net': (0xE803140, '81fe3e979741753f833d710000000074368b05a9304ffc2b05670000003d881300007723c7055200000000000000ff0554000000bed9797e48488d1580000000488d0d59000000e9e41a8af6'),
    'tun': (0xE803600, '81ffcf1703a3752781fe10270000751f833da9fbffff0074168b05e12b4ffc2b059ffbffff3d88130000770331c0c3e9dc6809f3'),
}
BTNS_ROW = '1b32e1300000000000000000000000000000000000000000'     # slot 0: label 0x30E1321B ("Back"), the rest empty
OLD_OWN = {0xE8031C0: 'state', 0xE8031C4: 'state', 0xE8031C8: 'state', 0xE8031E0: 'btns', 0xE803200: 'text'}

# new places: code in the free tail of the code page, data in the free end of our bss
NEW_CODE = {'sel': 0x8ECBAA0, 'net': 0x8ECBAE0, 'tun': 0x8ECBB40}   # clear of the QSSR code (up to 0x8ECB700)
SN_STATE, SN_BTNS, SN_TEXT, SN_TEXT_MAX = 0xE6E3B58, 0xE6E3B68, 0xE6E3B80, 0x80
NEW_DATA = {0xE8031C0: SN_STATE, 0xE8031C4: SN_STATE + 4, 0xE8031C8: SN_STATE + 8, 0xE8031E0: SN_BTNS, 0xE803200: SN_TEXT}
HOOKS = ((0x8B8C9A7, 'sel', 0x32643F0), (0x8259DA9, 'net', 0x50A4C70), (0x6B3F19A, 'tun', 0x1899F10))
DOT = 0x50A7309                                                    # jne -> jmp: the Store "new" dot never shows


def relocate(name):
    src, hexs = OLD[name]
    code = bytes.fromhex(hexs)
    dst = NEW_CODE[name]
    b = bytearray(code)
    done = 0
    for x in md.disasm(code, src):
        done += x.size
        off = target = None
        if (x.group(capstone.CS_GRP_JUMP) or x.group(capstone.CS_GRP_CALL)) and x.imm_size == 4:
            off, target = x.imm_offset, x.operands[0].imm
        elif 'rip' in x.op_str:
            off, target = x.disp_offset, x.address + x.size + x.disp
            assert struct.unpack_from('<i', x.bytes, off)[0] == x.disp
        if target is None or src <= target < src + len(code):
            continue                                              # inside the cave: moves along
        if target in NEW_DATA:
            nt = NEW_DATA[target]
        elif 0xE800000 <= target < 0xE840000:
            raise SystemExit(f'{name}: unmapped own-block target {target:#x}')
        else:
            nt = target                                           # the game's clock and functions stay where they are
        struct.pack_into('<i', b, x.address - src + off, nt - (dst + x.address - src + x.size))
    assert done == len(code), name
    return bytes(b)


def chunks(rva, data, orig):
    for i in range(0, len(data), 32):                             # the payload's patch lines are at most 64 bytes
        part = data[i:i + 32]
        yield rva + i, len(part), (orig[i:i + 32] if orig else bytes(len(part))).hex(), part.hex()


lines = []
for name in ('sel', 'net', 'tun'):
    c = relocate(name)
    assert new.rd(NEW_CODE[name], len(c)) == bytes(len(c)) and NEW_CODE[name] + len(c) <= 0x8ECC000
    lines += list(chunks(NEW_CODE[name], c, None))
lines += list(chunks(SN_BTNS, bytes.fromhex(BTNS_ROW), None))
# the three calls now go to our caves
for site, name, target in HOOKS:
    assert new.rd(site, 1) == b'\xe8' and site + 5 + struct.unpack('<i', new.rd(site + 1, 4))[0] == target, hex(site)
    orig = new.rd(site + 1, 4)
    rel = struct.pack('<i', NEW_CODE[name] - (site + 5))
    lines.append((site + 1, 4, orig.hex(), rel.hex()))
assert new.rd(DOT, 1) == b'\x75'
lines.append((DOT, 1, '75', 'eb'))

# the caves must not overlap each other
spans = sorted((NEW_CODE[n], NEW_CODE[n] + len(bytes.fromhex(OLD[n][1]))) for n in NEW_CODE)
assert all(spans[i][1] <= spans[i + 1][0] for i in range(len(spans) - 1)), spans

with open(os.path.join(TOOLS, '..', 'store.h'), 'w') as f:
    f.write('/* Offline Store notice for 01.003.001, made by tools/gen_store.py (idea and sites: lowbit, Leonida Enhanced Edition). */\n')
    f.write(f'#define SN_TEXT {SN_TEXT:#x}u\n#define SN_TEXT_MAX {SN_TEXT_MAX:#x}u\n#define SN_COUNT {SN_STATE + 8:#x}u\n')
    f.write('static const struct pline SN_L[] = {\n')
    for a, n, o, p in lines:
        f.write(f'  {{{a:#x}, {n}, "{o}", "{p}"}},\n')
    f.write('};\n')
print(len(lines), 'lines;', [(hex(NEW_CODE[n]), len(bytes.fromhex(OLD[n][1]))) for n in NEW_CODE])
