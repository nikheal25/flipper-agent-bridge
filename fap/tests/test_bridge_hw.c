/* Host tests for bridge_hw (no firmware needed). Build and run with tests/run.sh. */
#include "bridge_hw.h"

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

/* made-up UIDs: counting bytes, never a real tag's */
static const uint8_t UID_A[7] = {0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07};
static const uint8_t UID_B[7] = {0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x08};
static const uint8_t UID_LONG[10] = {0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x19};

static void test_tag_once(void) {
    TagDebounce d;
    memset(&d, 0xA5, sizeof(d));
    tag_debounce_reset(&d);
    CHECK(!d.valid);
    CHECK(tag_debounce(&d, UID_A, 7, 1000)); /* the first read is sent */
    /* resting in the field, read every 400 ms: never again, however long */
    for(uint32_t t = 1400; t < 60000; t += 400)
        CHECK(!tag_debounce(&d, UID_A, 7, t));
    /* away for less than 2 s, back: still the same tap */
    CHECK(!tag_debounce(&d, UID_A, 7, 59800 + 1999));
    /* away for 2 s exactly: a new tap */
    CHECK(tag_debounce(&d, UID_A, 7, 59800 + 1999 + TAG_ABSENT_MS));
    CHECK(!tag_debounce(&d, UID_A, 7, 59800 + 1999 + TAG_ABSENT_MS + 1));
}

static void test_tag_other(void) {
    TagDebounce d;
    tag_debounce_reset(&d);
    CHECK(tag_debounce(&d, UID_A, 7, 0));
    CHECK(tag_debounce(&d, UID_B, 7, 100)); /* another tag goes at once */
    CHECK(!tag_debounce(&d, UID_B, 7, 200));
    CHECK(tag_debounce(&d, UID_A, 7, 300)); /* and back */
    /* the same first bytes with another length are another tag */
    CHECK(tag_debounce(&d, UID_A, 4, 400));
    CHECK(!tag_debounce(&d, UID_A, 4, 500));
    CHECK(tag_debounce(&d, UID_LONG, 10, 600));
    CHECK(!tag_debounce(&d, UID_LONG, 10, 700));
}

static void test_tag_bad_input(void) {
    TagDebounce d;
    tag_debounce_reset(&d);
    CHECK(!tag_debounce(NULL, UID_A, 7, 0));
    CHECK(!tag_debounce(&d, NULL, 7, 0));
    CHECK(!tag_debounce(&d, UID_A, 0, 0));
    CHECK(!tag_debounce(&d, UID_A, 3, 0));
    CHECK(!tag_debounce(&d, UID_LONG, 11, 0));
    CHECK(!d.valid); /* nothing of it was kept */
    CHECK(tag_debounce(&d, UID_A, 7, 0));
    CHECK(!tag_debounce(&d, UID_A, 3, 1)); /* a bad read does not move the clock or the tag */
    CHECK(d.len == 7 && d.seen_ms == 0);
    tag_debounce_reset(NULL);
    tag_debounce_resume(NULL, 5);
}

static void test_tag_resume(void) {
    TagDebounce d;
    tag_debounce_reset(&d);
    tag_debounce_resume(&d, 500); /* nothing seen yet: nothing to keep */
    CHECK(!d.valid);
    CHECK(tag_debounce(&d, UID_A, 7, 1000));
    /* the reader was off for 10 s (another screen) with the tag left on the device */
    tag_debounce_resume(&d, 11000);
    CHECK(!tag_debounce(&d, UID_A, 7, 11300));
    CHECK(!tag_debounce(&d, UID_A, 7, 11700));
    /* without the resume the same read would have been a new tap */
    tag_debounce_reset(&d);
    CHECK(tag_debounce(&d, UID_A, 7, 1000));
    CHECK(tag_debounce(&d, UID_A, 7, 11300));
    /* after a resume a tag that was taken away is a new tap 2 s later */
    tag_debounce_resume(&d, 20000);
    CHECK(tag_debounce(&d, UID_A, 7, 20000 + TAG_ABSENT_MS));
}

static void test_tag_wrap(void) {
    TagDebounce d;
    tag_debounce_reset(&d);
    CHECK(tag_debounce(&d, UID_A, 7, UINT32_MAX - 100)); /* the clock wraps while it rests */
    CHECK(!tag_debounce(&d, UID_A, 7, 300));
    CHECK(!tag_debounce(&d, UID_A, 7, 700));
    CHECK(tag_debounce(&d, UID_A, 7, 700 + TAG_ABSENT_MS));
}

static void test_key_hold(void) {
    KeyDebounce d;
    memset(&d, 0xA5, sizeof(d));
    key_debounce_reset(&d);
    CHECK(key_debounce(&d, 0, 0x04, 0x08, 1000)); /* the press */
    /* repeat frames every 110 ms while held: once per 1.5 s */
    int counted = 0;
    for(uint32_t t = 1110; t < 1000 + 4 * KEY_HOLD_MS; t += 110)
        counted += key_debounce(&d, 0, 0x04, 0x08, t) ? 1 : 0;
    CHECK(counted == 3);
    key_debounce_reset(&d);
    CHECK(key_debounce(&d, 0, 0x04, 0x08, 0));
    CHECK(!key_debounce(&d, 0, 0x04, 0x08, KEY_HOLD_MS - 1));
    CHECK(key_debounce(&d, 0, 0x04, 0x08, KEY_HOLD_MS));
}

static void test_key_other(void) {
    KeyDebounce d;
    key_debounce_reset(&d);
    CHECK(key_debounce(&d, 0, 0x04, 0x08, 0));
    CHECK(key_debounce(&d, 0, 0x04, 0x09, 10)); /* another command */
    CHECK(key_debounce(&d, 0, 0x05, 0x09, 20)); /* another address */
    CHECK(key_debounce(&d, 1, 0x05, 0x09, 30)); /* another protocol */
    CHECK(!key_debounce(&d, 1, 0x05, 0x09, 40));
    CHECK(key_debounce(&d, 0, 0x04, 0x08, 50)); /* the first key again: it was not the last */
    CHECK(!key_debounce(NULL, 0, 0, 0, 0));
    key_debounce_reset(NULL);
    /* wrap */
    key_debounce_reset(&d);
    CHECK(key_debounce(&d, 0, 1, 2, UINT32_MAX - 10));
    CHECK(!key_debounce(&d, 0, 1, 2, 100));
    CHECK(key_debounce(&d, 0, 1, 2, KEY_HOLD_MS));
}

static void test_echo(void) {
    EchoGuard g;
    memset(&g, 0xA5, sizeof(g));
    echo_guard_reset(&g);
    CHECK(!echo_guard_blocks(&g, 0)); /* nothing was sent */
    CHECK(!echo_guard_blocks(&g, 123456));
    echo_guard_mark(&g, 1000);
    CHECK(echo_guard_blocks(&g, 1000));
    CHECK(echo_guard_blocks(&g, 1000 + IR_ECHO_MS - 1));
    CHECK(!echo_guard_blocks(&g, 1000 + IR_ECHO_MS));
    CHECK(!g.active);
    /* once over it stays over, also when the clock comes round to the same value */
    CHECK(!echo_guard_blocks(&g, 1000));
    echo_guard_mark(&g, 5000);
    echo_guard_mark(&g, 5200); /* a second transmit moves the window */
    CHECK(echo_guard_blocks(&g, 5200 + IR_ECHO_MS - 1));
    CHECK(!echo_guard_blocks(&g, 5200 + IR_ECHO_MS));
    echo_guard_mark(&g, UINT32_MAX - 50); /* wrap */
    CHECK(echo_guard_blocks(&g, 100));
    CHECK(!echo_guard_blocks(&g, IR_ECHO_MS));
    CHECK(!echo_guard_blocks(NULL, 0));
    echo_guard_mark(NULL, 0);
    echo_guard_reset(NULL);
}

/* Random reads and times: never a crash, never a bad state, and the rules hold against a plain
 * model kept next to the state machine. */
static void test_fuzz(void) {
    srand(20261114u);
    TagDebounce d;
    tag_debounce_reset(&d);
    uint8_t last[TAG_UID_MAX] = {0};
    size_t last_len = 0;
    uint32_t last_seen = 0;
    bool have = false;
    uint32_t now = (uint32_t)rand();
    for(int it = 0; it < 20000; it++) {
        now += (uint32_t)(rand() % 3000);
        uint8_t uid[TAG_UID_MAX + 2];
        for(size_t i = 0; i < sizeof(uid); i++)
            uid[i] = (uint8_t)(rand() % 3); /* few values, so the same UID comes back */
        size_t len = (size_t)(rand() % (TAG_UID_MAX + 3));
        if(rand() % 50 == 0) {
            tag_debounce_resume(&d, now);
            if(have) last_seen = now;
        }
        bool sent = tag_debounce(&d, uid, len, now);
        bool valid_len = len >= TAG_UID_MIN && len <= TAG_UID_MAX;
        bool expect = false;
        if(valid_len) {
            bool same = have && last_len == len && memcmp(last, uid, len) == 0;
            expect = !(same && now - last_seen < TAG_ABSENT_MS);
            memcpy(last, uid, len);
            last_len = len;
            last_seen = now;
            have = true;
        }
        CHECK(sent == expect);
        CHECK(d.len <= TAG_UID_MAX);
    }

    KeyDebounce k;
    key_debounce_reset(&k);
    EchoGuard g;
    echo_guard_reset(&g);
    uint32_t last_count[8] = {0};
    bool counted[8] = {false};
    int last_key = -1;
    uint32_t mark = 0;
    bool marked = false;
    for(int it = 0; it < 20000; it++) {
        now += (uint32_t)(rand() % 700);
        int key = rand() % 8;
        bool got = key_debounce(&k, key & 1, (uint32_t)(key >> 1), 7, now);
        bool expect = !(key == last_key && counted[key] && now - last_count[key] < KEY_HOLD_MS);
        CHECK(got == expect);
        if(got) {
            counted[key] = true;
            last_count[key] = now;
        }
        last_key = key;
        if(rand() % 20 == 0) {
            echo_guard_mark(&g, now);
            mark = now;
            marked = true;
        }
        bool blocks = echo_guard_blocks(&g, now);
        CHECK(blocks == (marked && now - mark < IR_ECHO_MS));
        if(!blocks) marked = false;
    }
}

int main(void) {
    struct {
        const char* name;
        void (*fn)(void);
    } tests[] = {
        {"tag_once", test_tag_once},
        {"tag_other", test_tag_other},
        {"tag_bad_input", test_tag_bad_input},
        {"tag_resume", test_tag_resume},
        {"tag_wrap", test_tag_wrap},
        {"key_hold", test_key_hold},
        {"key_other", test_key_other},
        {"echo", test_echo},
        {"fuzz", test_fuzz},
    };
    size_t n = sizeof(tests) / sizeof(tests[0]);
    for(size_t i = 0; i < n; i++) {
        int before = failures;
        tests[i].fn();
        printf("%-18s %s\n", tests[i].name, failures == before ? "ok" : "FAILED");
    }
    printf("%zu tests, %d checks, %d failures\n", n, checks, failures);
    return failures ? 1 : 0;
}
