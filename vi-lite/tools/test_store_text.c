/* PC test of store_text.h:  clang -Wall -Wextra -o /tmp/t tools/test_store_text.c && /tmp/t */
#include <stdio.h>
#include <stdlib.h>
#include "../store_text.h"

static int bad;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); bad++; } } while (0)

static size_t build(const char *s, char *out, size_t cap, int *cut) { return store_text_build(s, strlen(s), out, cap, cut); }

int main(void) {
    char o[64]; int cut;
    CHECK(build("hello", o, sizeof o, &cut) == 5 && !strcmp(o, "hello") && !cut);
    CHECK(build("a\nb\n", o, sizeof o, &cut) == 5 && !strcmp(o, "a~n~b"));                 /* trailing newline dropped */
    CHECK(build("a\r\n\r\nb  \r\n\r\n\r\n", o, sizeof o, &cut) == 8 && !strcmp(o, "a~n~~n~b"));   /* inner empty line kept */
    CHECK(build("\xEF\xBB\xBFhi", o, sizeof o, &cut) == 2 && !strcmp(o, "hi"));            /* BOM */
    CHECK(build("", o, sizeof o, &cut) == 0);
    CHECK(build("\n\n  \n", o, sizeof o, &cut) == 0);
    CHECK(build(STORE_DEFAULT, o, sizeof o, &cut) == strlen(STORE_DEFAULT) && !cut);
    /* too long: cut, NUL inside the buffer */
    CHECK(build("0123456789012345678901234567890123456789", o, 16, &cut) == 15 && cut && o[15] == 0);
    /* never inside a UTF-8 character (2-byte e-acute x 10 = 20 bytes, cap 8 -> 3 characters, 6 bytes) */
    CHECK(build("\xC3\xA9\xC3\xA9\xC3\xA9\xC3\xA9\xC3\xA9\xC3\xA9\xC3\xA9\xC3\xA9\xC3\xA9\xC3\xA9", o, 8, &cut) == 6 && cut);
    /* the second line does not fit: first line kept whole, no stray separator */
    CHECK(build("abcdefg\nxyz", o, 9, &cut) == 7 && cut && !strcmp(o, "abcdefg"));
    CHECK(build("abcd\nxyz", o, 9, &cut) == 8 && cut && !strcmp(o, "abcd~n~x"));
    /* game limit: SN_TEXT_MAX 0xC0 including the NUL */
    { char big[400], r[0xC0]; memset(big, 'x', sizeof big - 1); big[sizeof big - 1] = 0;
      CHECK(build(big, r, sizeof r, &cut) == 0xBF && cut); }
    if (!bad) puts("store_text tests passed");
    return bad != 0;
}
