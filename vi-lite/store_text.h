/* Text for the Offline Store notice: turns the lines of /data/vi-lite/store.txt into the one string the game shows,
 * with its own line break "~n~". Kept free of the payload so it can be tested on a PC (tools/test_store_text.c). */
#ifndef STORE_TEXT_H
#define STORE_TEXT_H
#include <stddef.h>
#include <string.h>

#define STORE_DEFAULT "The Store needs a PSN connection and is not available offline."

/* Fills out (at most cap bytes with the NUL) and returns the length; 0 = no text. *cut is set when something was left out. */
static size_t store_text_build(const char *raw, size_t len, char *out, size_t cap, int *cut) {
    size_t o = 0, keep = 0;
    int lines = 0;
    *cut = 0;
    if (!cap) return 0;
    if (len >= 3 && (unsigned char)raw[0] == 0xEF && (unsigned char)raw[1] == 0xBB && (unsigned char)raw[2] == 0xBF) { raw += 3; len -= 3; }
    size_t p = 0;
    while (p < len) {
        size_t e = p;
        while (e < len && raw[e] != '\n') e++;
        size_t n = e - p;
        while (n && (raw[p + n - 1] == '\r' || raw[p + n - 1] == ' ' || raw[p + n - 1] == '\t')) n--;
        size_t sep = lines ? 3 : 0;
        if (o + sep >= cap) { *cut = 1; break; }
        size_t room = cap - 1 - o - sep;
        if (n > room) {                                          /* cut inside the line, never inside a UTF-8 character */
            n = room;
            while (n && ((unsigned char)raw[p + n] & 0xC0) == 0x80) n--;
            *cut = 1;
        }
        if (sep) { memcpy(out + o, "~n~", 3); o += 3; }
        memcpy(out + o, raw + p, n); o += n; lines++;
        if (n) keep = o;                                         /* trailing empty lines are dropped */
        if (*cut) break;
        p = e + 1;
    }
    out[keep] = 0;
    return keep;
}
#endif
