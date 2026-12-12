/* Host tests for bridge_canned. Build and run with tests/run.sh. */
#include "bridge_canned.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int checks = 0;
static int failures = 0;

#define CHECK(cond)                                                         \
    do {                                                                    \
        checks++;                                                           \
        if(!(cond)) {                                                       \
            failures++;                                                     \
            fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
        }                                                                   \
    } while(0)

#define CHECK_STR(a, e)                                                                         \
    do {                                                                                        \
        checks++;                                                                               \
        if(strcmp((a), (e)) != 0) {                                                             \
            failures++;                                                                         \
            fprintf(                                                                            \
                stderr, "FAIL %s:%d: got \"%s\", want \"%s\"\n", __FILE__, __LINE__, (a), (e)); \
        }                                                                                       \
    } while(0)

static void test_defaults_and_round_trip(void) {
    Canned c;
    memset(&c, 0xA5, sizeof(c));
    canned_defaults(&c);
    CHECK(c.n == 5);
    CHECK_STR(canned_get(&c, 0), "Continue");
    CHECK_STR(canned_get(&c, 1), "Review your changes with a subagent");
    CHECK_STR(canned_get(&c, 5), "");
    CHECK_STR(canned_get(&c, 200), "");
    CHECK_STR(canned_get(NULL, 0), "");
    canned_defaults(NULL);
    char out[CANNED_TEXT_MAX];
    size_t n = canned_format(&c, out, sizeof(out));
    CHECK(n > 0 && n == strlen(out) && out[n - 1] == '\n');
    CHECK(strncmp(out, "# Agent Bridge", 14) == 0);
    Canned back;
    CHECK(canned_parse(out, n, &back) == 5);
    for(unsigned i = 0; i < 5; i++)
        CHECK_STR(canned_get(&back, i), canned_get(&c, i));
    /* caps */
    CHECK(canned_format(&c, out, n) == 0 && out[0] == 0); /* one byte short */
    CHECK(canned_format(&c, out, n + 1) == n);
    CHECK(canned_format(&c, NULL, 10) == 0);
    CHECK(canned_format(NULL, out, sizeof(out)) == 0 && out[0] == 0);
    memset(out, 'z', sizeof(out));
    CHECK(canned_format(&c, out, 0) == 0 && out[0] == 'z');
}

static void test_parse(void) {
    Canned c;
    const char* text = "  Continue  \r\n# a comment\n\n\t\nRun it\nlong\n";
    CHECK(canned_parse(text, strlen(text), &c) == 3);
    CHECK_STR(c.text[0], "Continue");
    CHECK_STR(c.text[1], "Run it");
    CHECK_STR(c.text[2], "long");
    CHECK(canned_parse(NULL, 5, &c) == 0 && c.n == 0);
    CHECK(canned_parse("", 0, &c) == 0);
    CHECK(canned_parse("x", 1, NULL) == 0);
    /* no final newline, len shorter than the text */
    CHECK(canned_parse("one\ntwo", 7, &c) == 2);
    CHECK_STR(c.text[1], "two");
    CHECK(canned_parse("one\ntwo", 4, &c) == 1);
    /* cut, sanitised, at most CANNED_MAX */
    char big[2000];
    size_t used = 0;
    for(int i = 0; i < 12; i++) {
        for(int k = 0; k < 100; k++)
            big[used++] = (char)('a' + (i + k) % 26);
        big[used++] = i == 3 ? '\x01' : ' ';
        big[used++] = '\n';
    }
    CHECK(canned_parse(big, used, &c) == CANNED_MAX);
    for(unsigned i = 0; i < CANNED_MAX; i++)
        CHECK(strlen(c.text[i]) == CANNED_LEN);
    const char odd[] = "a\x01"
                       "b\xff"
                       "c\n";
    CHECK(canned_parse(odd, sizeof(odd) - 1, &c) == 1);
    CHECK_STR(c.text[0], "a?b?c");
    const char nul[] = "a\0b\nc\n";
    CHECK(canned_parse(nul, sizeof(nul) - 1, &c) == 2);
    CHECK_STR(c.text[0], "a?b");
}

static void test_fuzz(void) {
    srand(17);
    char buf[600];
    char out[CANNED_TEXT_MAX];
    for(int round = 0; round < 20000; round++) {
        size_t len = (size_t)(rand() % (int)sizeof(buf));
        for(size_t i = 0; i < len; i++) {
            int r = rand() % 10;
            buf[i] = r < 2 ? '\n' : r < 3 ? '#' : r < 4 ? ' ' : (char)(rand() % 256);
        }
        Canned c;
        unsigned n = canned_parse(buf, len, &c);
        CHECK(n == c.n && n <= CANNED_MAX);
        for(unsigned i = 0; i < n; i++) {
            size_t l = strlen(c.text[i]);
            CHECK(l > 0 && l <= CANNED_LEN);
            CHECK(c.text[i][0] != '#' && c.text[i][0] != ' ' && c.text[i][l - 1] != ' ');
            for(size_t k = 0; k < l; k++)
                CHECK((unsigned char)c.text[i][k] >= 0x20 && (unsigned char)c.text[i][k] <= 0x7E);
        }
        size_t w = canned_format(&c, out, sizeof(out));
        CHECK(w > 0 && w < sizeof(out));
        Canned back;
        CHECK(canned_parse(out, w, &back) == n);
        for(unsigned i = 0; i < n; i++)
            CHECK_STR(back.text[i], c.text[i]);
    }
}

int main(void) {
    struct {
        const char* name;
        void (*fn)(void);
    } tests[] = {
        {"defaults_and_round_trip", test_defaults_and_round_trip},
        {"parse", test_parse},
        {"fuzz", test_fuzz},
    };
    for(size_t i = 0; i < sizeof(tests) / sizeof(tests[0]); i++) {
        int before = failures;
        tests[i].fn();
        printf("%-24s %s\n", tests[i].name, failures == before ? "ok" : "FAILED");
    }
    printf(
        "%d tests, %d checks, %d failures\n",
        (int)(sizeof(tests) / sizeof(tests[0])),
        checks,
        failures);
    return failures ? 1 : 0;
}
