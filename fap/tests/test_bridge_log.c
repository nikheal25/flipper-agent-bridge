/* Host tests for bridge_log (no firmware needed). Build and run with tests/run.sh.
 *
 * Same tiny runner as test_bridge_msg.c: CHECK(cond) counts failures, main exits non-zero if any
 * check failed.
 */
#include "bridge_log.h"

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

#define CHECK_STR(actual, expected)                                                               \
    do {                                                                                          \
        checks++;                                                                                 \
        const char* a_ = (actual);                                                                \
        const char* e_ = (expected);                                                              \
        if(strcmp(a_, e_) != 0) {                                                                 \
            failures++;                                                                           \
            fprintf(stderr, "FAIL %s:%d: got \"%s\", want \"%s\"\n", __FILE__, __LINE__, a_, e_); \
        }                                                                                         \
    } while(0)

static bool printable_line(const char* s, size_t n) {
    if(n == 0 || s[n - 1] != '\n' || s[n] != 0) return false;
    for(size_t i = 0; i + 1 < n; i++) {
        if((unsigned char)s[i] < 0x20 || (unsigned char)s[i] > 0x7E) return false;
    }
    return true;
}

/* ---------- line format -------------------------------------------------------------- */

static void test_format(void) {
    char out[LOG_LINE_LEN];
    size_t n = log_line_format(out, sizeof(out), 1234, "start mode=%s", "rpc");
    CHECK_STR(out, "     1.234 start mode=rpc\n");
    CHECK(n == strlen(out));

    log_line_format(out, sizeof(out), 0, "x");
    CHECK_STR(out, "     0.000 x\n");
    log_line_format(out, sizeof(out), 61005, "y");
    CHECK_STR(out, "    61.005 y\n");
    log_line_format(out, sizeof(out), 4294967295u, "max");
    CHECK_STR(out, "4294967.295 max\n");

    /* newlines, tabs and high bytes from the computer never break the one-line-per-entry rule */
    n = log_line_format(out, sizeof(out), 5, "sid=%s", "a\nb\tc\x80\xff");
    CHECK_STR(out, "     0.005 sid=a?b?c??\n");
    CHECK(printable_line(out, n));

    /* NULL format: just the stamp */
    n = log_line_format(out, sizeof(out), 7, NULL);
    CHECK_STR(out, "     0.007 \n");
}

static void test_format_cut(void) {
    char out[LOG_LINE_LEN];
    char big[400];
    memset(big, 'a', sizeof(big) - 1);
    big[sizeof(big) - 1] = 0;
    size_t n = log_line_format(out, sizeof(out), 1, "%s", big);
    CHECK(n == LOG_LINE_LEN - 1);
    CHECK(strlen(out) == LOG_LINE_LEN - 1);
    CHECK(printable_line(out, n));

    /* exactly full: no cut */
    char exact[LOG_LINE_LEN];
    size_t text = LOG_LINE_LEN - 2 - strlen("     0.001 ");
    memset(exact, 'b', text);
    exact[text] = 0;
    n = log_line_format(out, sizeof(out), 1, "%s", exact);
    CHECK(n == LOG_LINE_LEN - 1);
    CHECK(out[n - 2] == 'b');

    /* tiny buffers */
    char t[8];
    memset(t, 'z', sizeof(t));
    CHECK(log_line_format(t, 0, 1, "x") == 0);
    CHECK(t[0] == 'z'); /* cap 0: nothing written */
    CHECK(log_line_format(t, 1, 1, "x") == 0);
    CHECK(t[0] == 0);
    CHECK(log_line_format(t, 2, 1, "x") == 1);
    CHECK_STR(t, "\n");
    CHECK(log_line_format(t, 5, 1, "x") == 4);
    CHECK_STR(t, "   \n"); /* the stamp itself is cut, the line still ends */
    CHECK(log_line_format(NULL, 10, 1, "x") == 0);
}

/* ---------- ring --------------------------------------------------------------------- */

static void test_ring_fifo(void) {
    LogRing r;
    log_ring_init(&r);
    char out[LOG_LINE_LEN];
    CHECK(log_ring_count(&r) == 0);
    CHECK(!log_ring_pop(&r, out, sizeof(out)));

    CHECK(log_ring_push(&r, "one\n"));
    CHECK(log_ring_push(&r, "two\n"));
    CHECK(log_ring_count(&r) == 2);
    CHECK(log_ring_pop(&r, out, sizeof(out)));
    CHECK_STR(out, "one\n");
    CHECK(log_ring_pop(&r, out, sizeof(out)));
    CHECK_STR(out, "two\n");
    CHECK(!log_ring_pop(&r, out, sizeof(out)));
    CHECK(log_ring_take_dropped(&r) == 0);

    /* NULL pushes an empty line; pop with no buffer just discards */
    CHECK(log_ring_push(&r, NULL));
    CHECK(log_ring_pop(&r, out, sizeof(out)));
    CHECK_STR(out, "");
    CHECK(log_ring_push(&r, "gone\n"));
    CHECK(log_ring_pop(&r, NULL, 0));
    CHECK(log_ring_count(&r) == 0);
}

static void test_ring_full_drops_newest(void) {
    LogRing r;
    log_ring_init(&r);
    char line[16];
    char out[LOG_LINE_LEN];
    /* move head off zero first so the ring wraps */
    for(int i = 0; i < 5; i++) {
        CHECK(log_ring_push(&r, "pre\n"));
        CHECK(log_ring_pop(&r, out, sizeof(out)));
    }
    for(int i = 0; i < LOG_RING_LEN; i++) {
        snprintf(line, sizeof(line), "l%d\n", i);
        CHECK(log_ring_push(&r, line));
    }
    CHECK(log_ring_count(&r) == LOG_RING_LEN);
    CHECK(!log_ring_push(&r, "late1\n"));
    CHECK(!log_ring_push(&r, "late2\n"));
    CHECK(log_ring_count(&r) == LOG_RING_LEN);
    for(int i = 0; i < LOG_RING_LEN; i++) {
        snprintf(line, sizeof(line), "l%d\n", i);
        CHECK(log_ring_pop(&r, out, sizeof(out)));
        CHECK_STR(out, line);
    }
    CHECK(!log_ring_pop(&r, out, sizeof(out)));
    CHECK(log_ring_take_dropped(&r) == 2);
    CHECK(log_ring_take_dropped(&r) == 0);

    /* the dropped count saturates instead of wrapping */
    for(int i = 0; i < LOG_RING_LEN; i++)
        log_ring_push(&r, "x\n");
    for(long i = 0; i < 70000; i++)
        log_ring_push(&r, "y\n");
    CHECK(log_ring_take_dropped(&r) == UINT16_MAX);
}

static void test_ring_cuts_long_lines(void) {
    LogRing r;
    log_ring_init(&r);
    char big[LOG_LINE_LEN * 2];
    memset(big, 'q', sizeof(big) - 1);
    big[sizeof(big) - 1] = 0;
    CHECK(log_ring_push(&r, big));
    char out[LOG_LINE_LEN * 2];
    CHECK(log_ring_pop(&r, out, sizeof(out)));
    CHECK(strlen(out) == LOG_LINE_LEN - 1);
    CHECK(out[LOG_LINE_LEN - 2] == '\n'); /* a cut line still ends the entry */

    /* popping into a small buffer cuts and terminates */
    CHECK(log_ring_push(&r, "abcdefgh\n"));
    char small[4];
    CHECK(log_ring_pop(&r, small, sizeof(small)));
    CHECK_STR(small, "abc");
}

/* ---------- rotation ----------------------------------------------------------------- */

static void test_should_rotate(void) {
    CHECK(!log_should_rotate(0, 10, LOG_FILE_CAP));
    CHECK(!log_should_rotate(0, LOG_FILE_CAP * 2, LOG_FILE_CAP)); /* empty file: write anyway */
    CHECK(!log_should_rotate(LOG_FILE_CAP - 10, 10, LOG_FILE_CAP)); /* lands exactly on the cap */
    CHECK(log_should_rotate(LOG_FILE_CAP - 10, 11, LOG_FILE_CAP));
    CHECK(log_should_rotate(LOG_FILE_CAP, 1, LOG_FILE_CAP));
    CHECK(log_should_rotate(UINT64_MAX / 2, 1, LOG_FILE_CAP));
    CHECK(!log_should_rotate(1, 0, 1));
}

/* What log_flush does with the rule: append, rotate to ".1" first when needed. Neither file ever
 * passes the cap and nothing is lost except what is older than the rotated file. */
static void test_rotation_simulation(void) {
    uint64_t cur = 0, old = 0;
    unsigned rotations = 0;
    char line[LOG_LINE_LEN];
    for(uint32_t i = 0; i < 2000; i++) {
        size_t len = log_line_format(
            line,
            sizeof(line),
            i * 37,
            "msg op=show sid=claude:%u n=%u",
            (unsigned)(i % 9),
            (unsigned)i);
        if(log_should_rotate(cur, len, LOG_FILE_CAP)) {
            old = cur;
            cur = 0;
            rotations++;
        }
        cur += len;
        CHECK(cur <= LOG_FILE_CAP);
        CHECK(old <= LOG_FILE_CAP);
    }
    CHECK(rotations >= 3);
    CHECK(old > LOG_FILE_CAP - LOG_LINE_LEN); /* the rotated file was full, not cut early */
}

/* ---------- message summary ---------------------------------------------------------- */

static size_t describe(char* out, size_t cap, const char* msg) {
    return log_describe_message(out, cap, msg, strlen(msg));
}

/* describe(msg) is head + " bytes=<strlen(msg)>" */
#define CHECK_DESCRIBE(msg, head)                                                           \
    do {                                                                                    \
        char got_[LOG_DESC_LEN];                                                            \
        char want_[LOG_DESC_LEN];                                                           \
        describe(got_, sizeof(got_), (msg));                                                \
        snprintf(want_, sizeof(want_), "%s bytes=%lu", (head), (unsigned long)strlen(msg)); \
        CHECK_STR(got_, want_);                                                             \
    } while(0)

static void test_describe(void) {
    char out[LOG_DESC_LEN];
    const char* full =
        "op=show\nsid=claude:abc\nagent=claude\nstate=ask\ntitle=Deploy?\nbody=main is green\n"
        "opts=Ship|Hold|Back\nid=req_1\nmeta=ctx 48k\nquiet=1\n";
    size_t n = describe(out, sizeof(out), full);
    char want[LOG_DESC_LEN];
    snprintf(
        want,
        sizeof(want),
        "op=show sid=claude:abc state=ask title=7 body=13 opts=3 meta=7 quiet=1 bytes=%lu",
        (unsigned long)strlen(full));
    CHECK_STR(out, want);
    CHECK(n == strlen(out));

    /* defaults: no op, no sid, no state; optional keys absent */
    CHECK_DESCRIBE("title=hi\n", "op=show sid=- state=- title=2 body=0");
    CHECK_DESCRIBE(
        "op=remove\nsid=cursor:web\n", "op=remove sid=cursor:web state=- title=0 body=0");
    CHECK_DESCRIBE(
        "op=\nsid=x\n", "op= sid=x state=- title=0 body=0"); /* raw: the parser reads show */

    /* quiet as the parser reads it; empty opts count zero; no trailing newline */
    CHECK_DESCRIBE("sid=a\nquiet=0\nopts=", "op=show sid=a state=- title=0 body=0 opts=0 quiet=0");
    CHECK_DESCRIBE(
        "sid=a\nquiet=yes\nmeta=", "op=show sid=a state=- title=0 body=0 meta=0 quiet=1");
    CHECK_DESCRIBE("sid=a\nquiet=\nopts=x", "op=show sid=a state=- title=0 body=0 opts=1 quiet=0");

    /* lines without '=' and unknown keys are skipped here (the parser counts them) */
    CHECK_DESCRIBE("garbage\nzzz=1\n\nsid=s\n", "op=show sid=s state=- title=0 body=0");
    /* the last value of a repeated key wins, as in the parser */
    CHECK_DESCRIBE("sid=a\nsid=b\nstate=x\n", "op=show sid=b state=x title=0 body=0");

    /* empty and NULL input */
    CHECK(log_describe_message(out, sizeof(out), "", 0) > 0);
    CHECK_STR(out, "op=show sid=- state=- title=0 body=0 bytes=0");
    log_describe_message(out, sizeof(out), NULL, 0);
    CHECK_STR(out, "op=show sid=- state=- title=0 body=0 bytes=0");
    log_describe_message(out, sizeof(out), NULL, 99);
    CHECK_STR(out, "op=show sid=- state=- title=0 body=0 bytes=99");
}

static void test_describe_raw_lengths_and_cuts(void) {
    char msg[1200];
    char out[LOG_DESC_LEN];
    /* a long sid prints LOG_VALUE_MAX bytes; title and body report their raw lengths */
    size_t used = (size_t)snprintf(msg, sizeof(msg), "sid=");
    for(int i = 0; i < 90; i++)
        msg[used++] = 's';
    used += (size_t)snprintf(msg + used, sizeof(msg) - used, "\ntitle=");
    for(int i = 0; i < 300; i++)
        msg[used++] = 't';
    used += (size_t)snprintf(msg + used, sizeof(msg) - used, "\nbody=");
    for(int i = 0; i < 700; i++)
        msg[used++] = 'b';
    msg[used] = 0;
    log_describe_message(out, sizeof(out), msg, used);
    char want[LOG_DESC_LEN];
    char sid[LOG_VALUE_MAX + 1];
    memset(sid, 's', LOG_VALUE_MAX);
    sid[LOG_VALUE_MAX] = 0;
    snprintf(
        want,
        sizeof(want),
        "op=show sid=%s state=- title=300 body=700 bytes=%lu",
        sid,
        (unsigned long)used);
    CHECK_STR(out, want);

    /* a small buffer cuts but stays terminated */
    char small[16];
    size_t n = log_describe_message(small, sizeof(small), msg, used);
    CHECK(n == sizeof(small) - 1);
    CHECK(strlen(small) == sizeof(small) - 1);
    CHECK(!strncmp(small, "op=show sid=sss", sizeof(small) - 1));
    char one[1];
    CHECK(log_describe_message(one, 1, msg, used) == 0);
    CHECK(one[0] == 0);
    CHECK(log_describe_message(NULL, 10, msg, used) == 0);

    /* a NUL inside a value ends what is printed of it, never the scan */
    const char nul[] = "sid=a\0b\nstate=done\n";
    log_describe_message(out, sizeof(out), nul, sizeof(nul) - 1);
    CHECK_STR(out, "op=show sid=a state=done title=0 body=0 bytes=19");
}

/* ---------- fuzz --------------------------------------------------------------------- */

static void test_fuzz(void) {
    srand(4242);
    char buf[700];
    char desc[LOG_DESC_LEN];
    char line[LOG_LINE_LEN];
    const char* keys[] = {
        "op=", "sid=", "state=", "title=", "body=", "opts=", "meta=", "quiet=", "\n", "|", "="};
    LogRing r;
    log_ring_init(&r);
    for(int round = 0; round < 20000; round++) {
        size_t len = (size_t)(rand() % (int)sizeof(buf));
        for(size_t i = 0; i < len; i++) {
            if(rand() % 4 == 0) {
                const char* k = keys[rand() % (int)(sizeof(keys) / sizeof(keys[0]))];
                size_t kl = strlen(k);
                if(i + kl <= len) {
                    memcpy(buf + i, k, kl);
                    i += kl - 1;
                    continue;
                }
            }
            buf[i] = (char)(rand() % 256);
        }
        size_t cap = 1 + (size_t)(rand() % (int)sizeof(desc));
        size_t n = log_describe_message(desc, cap, buf, len);
        CHECK(n < cap);
        CHECK(strlen(desc) == n);

        size_t m =
            log_line_format(line, sizeof(line), (uint32_t)rand(), "msg %s ignored=%u", desc, 3u);
        CHECK(m == strlen(line));
        CHECK(printable_line(line, m));
        if(rand() % 3) {
            log_ring_push(&r, line);
        } else {
            char out[LOG_LINE_LEN];
            log_ring_pop(&r, out, sizeof(out));
        }
        CHECK(log_ring_count(&r) <= LOG_RING_LEN);
    }
}

int main(void) {
    struct {
        const char* name;
        void (*fn)(void);
    } tests[] = {
        {"format", test_format},
        {"format_cut", test_format_cut},
        {"ring_fifo", test_ring_fifo},
        {"ring_full_drops_newest", test_ring_full_drops_newest},
        {"ring_cuts_long_lines", test_ring_cuts_long_lines},
        {"should_rotate", test_should_rotate},
        {"rotation_simulation", test_rotation_simulation},
        {"describe", test_describe},
        {"describe_raw_lengths", test_describe_raw_lengths_and_cuts},
        {"fuzz", test_fuzz},
    };
    size_t n = sizeof(tests) / sizeof(tests[0]);
    for(size_t i = 0; i < n; i++) {
        int before = failures;
        tests[i].fn();
        printf("%-22s %s\n", tests[i].name, failures == before ? "ok" : "FAILED");
    }
    printf("%zu tests, %d checks, %d failures\n", n, checks, failures);
    return failures ? 1 : 0;
}
