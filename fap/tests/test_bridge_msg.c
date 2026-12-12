/* Host tests for bridge_msg (no firmware needed). Build and run with tests/run.sh.
 *
 * A tiny runner: CHECK(cond) counts failures, main exits non-zero if any check failed.
 */
#include "bridge_msg.h"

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

/* ---------- helpers ---------------------------------------------------------------- */

static void reset(BridgeModel* m) {
    memset(m, 0, sizeof(*m));
}

static void apply(BridgeModel* m, const char* msg) {
    apply_message(m, msg, strlen(msg));
}

/* Session touched by the last apply (caller checks last_sess >= 0 first). */
static Session* last(BridgeModel* m) {
    return &m->sessions[m->last_sess];
}

static bool all_char(const char* s, char c, size_t n) {
    if(strlen(s) != n) return false;
    for(size_t i = 0; i < n; i++) {
        if(s[i] != c) return false;
    }
    return true;
}

/* "sid=S\n<key>=<n times c>\n" appended with extra. */
static void
    fill_message(char* buf, size_t cap, const char* key, char c, size_t n, const char* extra) {
    size_t used = (size_t)snprintf(buf, cap, "sid=S\n%s=", key);
    for(size_t i = 0; i < n && used + 1 < cap; i++)
        buf[used++] = c;
    buf[used] = 0;
    snprintf(buf + used, cap - used, "\n%s", extra);
}

/* ---------- parsing ---------------------------------------------------------------- */

static void test_parse_every_key(void) {
    BridgeModel m;
    reset(&m);
    apply(
        &m,
        "sid=claude:demo\nagent=claude\nproject=demo\nstate=done\ntitle=Build\nbody=All green\n");
    CHECK(m.last_sess == 0);
    CHECK(!m.last_removed);
    Session* s = last(&m);
    CHECK(s->used);
    CHECK_STR(s->sid, "claude:demo");
    CHECK_STR(s->agent, "claude");
    CHECK_STR(s->project, "demo");
    CHECK(s->state == StateDone);
    CHECK_STR(s->title, "Build");
    CHECK_STR(s->body, "All green");
    CHECK(s->seq == 1);
    CHECK(m.seq == 1);
    CHECK(!m.ask.active);

    /* id + opts + state=ask on the same session */
    apply(&m, "sid=claude:demo\nstate=ask\nid=q7\ntitle=Deploy?\nopts=Yes|No\n");
    CHECK(m.last_sess == 0);
    CHECK(s->state == StateAsk);
    CHECK(s->seq == 2);
    CHECK(m.ask.active);
    CHECK(m.ask.sess == 0);
    CHECK_STR(m.ask.id, "q7");
    CHECK(m.ask.n_opts == 2);
    CHECK_STR(m.ask.opts[0], "Yes");
    CHECK_STR(m.ask.opts[1], "No");
    CHECK(m.ask.cursor == 0);

    /* op=remove is the last key */
    apply(&m, "sid=claude:demo\nop=remove\n");
    CHECK(m.last_removed);
    CHECK(m.last_sess == -1);
    CHECK(session_count(&m) == 0);
}

static void test_missing_sid(void) {
    BridgeModel m;
    reset(&m);
    apply(&m, "agent=claude\nproject=demo\n");
    CHECK_STR(last(&m)->sid, "claude:demo");

    apply(&m, "project=demo\n");
    CHECK_STR(last(&m)->sid, "agent:demo");
    CHECK_STR(last(&m)->agent, "agent");

    apply(&m, "title=x\n");
    CHECK_STR(last(&m)->sid, "agent:");

    apply_message(&m, "", 0); /* empty message: same fallback sid, no crash */
    CHECK_STR(last(&m)->sid, "agent:");
    CHECK(session_count(&m) == 3);

    apply(&m, "sid=\nagent=cursor\n"); /* explicit empty sid falls back too */
    CHECK_STR(last(&m)->sid, "cursor:");

    /* the fallback sid is the key, so a later message with the same agent/project matches */
    apply(&m, "agent=claude\nproject=demo\ntitle=again\n");
    CHECK(session_count(&m) == 4);
    CHECK_STR(last(&m)->title, "again");
}

static void test_ignored_input(void) {
    BridgeModel m;
    reset(&m);
    apply(&m, "sid=s\nfoo=bar\nbody=ok\nSID=upper\n");
    CHECK(session_count(&m) == 1);
    CHECK_STR(last(&m)->sid, "s");
    CHECK_STR(last(&m)->body, "ok");

    apply(&m, "garbage line\n\n   \nsid=s\n=novalue\n");
    CHECK(session_count(&m) == 1);
    CHECK_STR(last(&m)->sid, "s");

    apply(&m, "sid=s\ntitle=Hi"); /* no trailing newline */
    CHECK_STR(last(&m)->title, "Hi");

    apply(&m, "sid=s\ntitle=One\ntitle=Two\n"); /* last value wins */
    CHECK_STR(last(&m)->title, "Two");

    /* a NUL inside the value is copied, so the string ends there; nothing after it is read */
    apply_message(&m, "sid=a\0b\ntitle=x\n", 15);
    CHECK_STR(last(&m)->sid, "a");
    CHECK_STR(last(&m)->title, "x");

    /* a message with only an '=' inside a key, no value */
    apply(&m, "sid=s\ntitle=\n");
    CHECK_STR(last(&m)->title, "");
}

static void test_state_parsing(void) {
    CHECK(parse_state("running", 7) == StateRunning);
    CHECK(parse_state("ask", 3) == StateAsk);
    CHECK(parse_state("done", 4) == StateDone);
    CHECK(parse_state("failed", 6) == StateFailed);
    CHECK(parse_state("bogus", 5) == StateIdle);
    CHECK(parse_state("don", 3) == StateIdle);
    CHECK(parse_state("done!", 5) == StateIdle);
    CHECK(parse_state("", 0) == StateIdle);

    BridgeModel m;
    reset(&m);
    apply(&m, "sid=s\n");
    CHECK(last(&m)->state == StateRunning); /* missing state */
    apply(&m, "sid=s\nstate=failed\n");
    CHECK(last(&m)->state == StateFailed);
    apply(&m, "sid=s\nstate=idle\n");
    CHECK(last(&m)->state == StateIdle);
    apply(&m, "sid=s\nstate=ask\n");
    CHECK(last(&m)->state == StateAsk);
    CHECK(m.ask.active);
}

static void test_key_is(void) {
    CHECK(key_is("sid", 3, "sid"));
    CHECK(!key_is("sid", 2, "sid"));
    CHECK(!key_is("side", 4, "sid"));
    CHECK(!key_is("sidx", 3, "sidx"));
    CHECK(key_is("", 0, ""));
}

/* ---------- truncation ------------------------------------------------------------- */

static void test_truncation(void) {
    static char msg[4096];
    BridgeModel m;

    struct {
        const char* key;
        size_t cap;
    } fields[] = {
        {"agent", AGENT_LEN},
        {"project", PROJECT_LEN},
        {"title", TITLE_LEN},
        {"body", BODY_LEN},
    };
    for(size_t i = 0; i < sizeof(fields) / sizeof(fields[0]); i++) {
        reset(&m);
        fill_message(msg, sizeof(msg), fields[i].key, 'A', 2000, "");
        apply(&m, msg);
        Session* s = last(&m);
        const char* f = NULL;
        if(!strcmp(fields[i].key, "agent")) f = s->agent;
        if(!strcmp(fields[i].key, "project")) f = s->project;
        if(!strcmp(fields[i].key, "title")) f = s->title;
        if(!strcmp(fields[i].key, "body")) f = s->body;
        CHECK(f && all_char(f, 'A', fields[i].cap));
        CHECK_STR(s->sid, "S");
    }

    /* sid itself */
    reset(&m);
    memcpy(msg, "sid=", 4);
    memset(msg + 4, 'A', 2000);
    memcpy(msg + 2004, "\n", 2);
    apply(&m, msg);
    CHECK(all_char(last(&m)->sid, 'A', SID_LEN));
    CHECK(session_find(&m, last(&m)->sid) == 0);

    /* id */
    reset(&m);
    fill_message(msg, sizeof(msg), "id", 'A', 2000, "state=ask\n");
    apply(&m, msg);
    CHECK(m.ask.active);
    CHECK(all_char(m.ask.id, 'A', ID_LEN));

    /* one huge option: raw opts are capped at MAX_OPTS * (OPT_LEN + 1), then the option at OPT_LEN */
    reset(&m);
    fill_message(msg, sizeof(msg), "opts", 'A', 2000, "");
    apply(&m, msg);
    CHECK(m.ask.active);
    CHECK(m.ask.n_opts == 1);
    CHECK(all_char(m.ask.opts[0], 'A', OPT_LEN));

    /* four options of exactly OPT_LEN fit the raw buffer */
    reset(&m);
    {
        size_t n = (size_t)snprintf(msg, sizeof(msg), "sid=S\nopts=");
        for(int o = 0; o < MAX_OPTS; o++) {
            if(o) msg[n++] = '|';
            memset(msg + n, 'B', OPT_LEN);
            n += OPT_LEN;
        }
        msg[n++] = '\n';
        msg[n] = 0;
    }
    apply(&m, msg);
    CHECK(m.ask.n_opts == MAX_OPTS);
    for(int o = 0; o < MAX_OPTS; o++)
        CHECK(all_char(m.ask.opts[o], 'B', OPT_LEN));

    /* four options of 30: each cut to OPT_LEN, and the raw cap of 100 bytes leaves 7 for the last */
    reset(&m);
    {
        size_t n = (size_t)snprintf(msg, sizeof(msg), "sid=S\nopts=");
        for(int o = 0; o < MAX_OPTS; o++) {
            if(o) msg[n++] = '|';
            memset(msg + n, 'C', 30);
            n += 30;
        }
        msg[n++] = '\n';
        msg[n] = 0;
    }
    apply(&m, msg);
    CHECK(m.ask.n_opts == MAX_OPTS);
    CHECK(all_char(m.ask.opts[0], 'C', OPT_LEN));
    CHECK(all_char(m.ask.opts[1], 'C', OPT_LEN));
    CHECK(all_char(m.ask.opts[2], 'C', OPT_LEN));
    CHECK(all_char(m.ask.opts[3], 'C', 7));

    /* 2 KB of 'A' with no '=' and no newline: ignored line, fallback session, no overflow */
    reset(&m);
    memset(msg, 'A', 2048);
    msg[2048] = 0;
    apply(&m, msg);
    CHECK(session_count(&m) == 1);
    CHECK_STR(last(&m)->sid, "agent:");

    /* 2 KB of 'A' as an unknown key */
    reset(&m);
    memset(msg, 'A', 2048);
    memcpy(msg + 1000, "=", 1);
    msg[2048] = 0;
    apply(&m, msg);
    CHECK(session_count(&m) == 1);
    CHECK_STR(last(&m)->title, "");

    /* every field at once in one ~2 KB message */
    reset(&m);
    {
        const char* keys[] = {"sid", "agent", "project", "title", "body", "id", "opts"};
        size_t n = 0;
        for(size_t k = 0; k < sizeof(keys) / sizeof(keys[0]); k++) {
            n += (size_t)snprintf(msg + n, sizeof(msg) - n, "%s=", keys[k]);
            size_t fill = strcmp(keys[k], "body") == 0 ? BODY_LEN + 100 :
                                                         280; /* past every limit */
            memset(msg + n, 'A', fill);
            n += fill;
            msg[n++] = '\n';
        }
        n += (size_t)snprintf(msg + n, sizeof(msg) - n, "state=ask\n");
        CHECK(n > 2000 && n < sizeof(msg));
    }
    apply(&m, msg);
    Session* s = last(&m);
    CHECK(all_char(s->sid, 'A', SID_LEN));
    CHECK(all_char(s->agent, 'A', AGENT_LEN));
    CHECK(all_char(s->project, 'A', PROJECT_LEN));
    CHECK(all_char(s->title, 'A', TITLE_LEN));
    CHECK(all_char(s->body, 'A', BODY_LEN));
    CHECK(all_char(m.ask.id, 'A', ID_LEN));
    CHECK(m.ask.n_opts == 1);
    CHECK(all_char(m.ask.opts[0], 'A', OPT_LEN));
}

/* ---------- body newline unescape ---------------------------------------------------- */

static void test_unescape(void) {
    char buf[64];

    strcpy(buf, "one\\ntwo");
    unescape_newlines(buf);
    CHECK_STR(buf, "one\ntwo");

    strcpy(buf, "\\nlead\\n\\ntrail\\n");
    unescape_newlines(buf);
    CHECK_STR(buf, "\nlead\n\ntrail\n");

    strcpy(buf, "lone\\");
    unescape_newlines(buf);
    CHECK_STR(buf, "lone\\");

    strcpy(buf, "\\");
    unescape_newlines(buf);
    CHECK_STR(buf, "\\");

    strcpy(buf, "");
    unescape_newlines(buf);
    CHECK_STR(buf, "");

    strcpy(buf, "a\\\\nb"); /* backslash backslash n: the second backslash pairs with n */
    unescape_newlines(buf);
    CHECK_STR(buf, "a\\\nb");

    strcpy(buf, "\\x\\t\\N");
    unescape_newlines(buf);
    CHECK_STR(buf, "\\x\\t\\N");

    /* through apply_message */
    BridgeModel m;
    reset(&m);
    apply(&m, "sid=s\nbody=line1\\nline2\n");
    CHECK_STR(last(&m)->body, "line1\nline2");

    /* body of BODY_LEN - 1 chars + "\n" escape: BODY_LEN + 1 raw bytes, BODY_LEN characters once
     * unescaped, so the escape survives (the cut is on the unescaped text, as the computer cuts
     * before it escapes) */
    static char msg[1024];
    fill_message(msg, sizeof(msg), "body", 'A', BODY_LEN - 1, "");
    size_t n = strlen(msg);
    msg[n - 1] = '\\'; /* overwrite the newline */
    msg[n] = 'n';
    msg[n + 1] = '\n';
    msg[n + 2] = 0;
    apply(&m, msg);
    CHECK(strlen(last(&m)->body) == BODY_LEN);
    CHECK(last(&m)->body[BODY_LEN - 1] == '\n');
    CHECK(last(&m)->body[BODY_LEN - 2] == 'A');

    /* BODY_LEN - 2 chars + "\n": BODY_LEN raw bytes, the escape survives and shrinks the body */
    fill_message(msg, sizeof(msg), "body", 'A', BODY_LEN - 2, "");
    n = strlen(msg);
    msg[n - 1] = '\\';
    msg[n] = 'n';
    msg[n + 1] = '\n';
    msg[n + 2] = 0;
    apply(&m, msg);
    CHECK(strlen(last(&m)->body) == BODY_LEN - 1);
    CHECK(last(&m)->body[BODY_LEN - 2] == '\n');

    /* titles are not unescaped */
    apply(&m, "sid=s\ntitle=a\\nb\n");
    CHECK_STR(last(&m)->title, "a\\nb");
}

/* ---------- options ---------------------------------------------------------------- */

static void test_opts(void) {
    BridgeModel m;
    reset(&m);

    apply(&m, "sid=s\nstate=ask\nopts=Only\n");
    CHECK(m.ask.active && m.ask.n_opts == 1);
    CHECK_STR(m.ask.opts[0], "Only");

    apply(&m, "sid=s\nstate=ask\nopts=A|B|C|D\n");
    CHECK(m.ask.n_opts == 4);
    CHECK_STR(m.ask.opts[0], "A");
    CHECK_STR(m.ask.opts[3], "D");

    apply(&m, "sid=s\nstate=ask\nopts=1|2|3|4|5|6\n");
    CHECK(m.ask.n_opts == 4);
    CHECK_STR(m.ask.opts[0], "1");
    CHECK_STR(m.ask.opts[1], "2");
    CHECK_STR(m.ask.opts[2], "3");
    CHECK_STR(m.ask.opts[3], "4");

    apply(&m, "sid=s\nstate=ask\n"); /* no opts key */
    CHECK(m.ask.active && m.ask.n_opts == 1);
    CHECK_STR(m.ask.opts[0], "OK");
    CHECK_STR(m.ask.id, "");

    apply(&m, "sid=s\nstate=ask\nopts=\nid=q\n"); /* empty opts value */
    CHECK(m.ask.active && m.ask.n_opts == 1);
    CHECK_STR(m.ask.opts[0], "OK");
    CHECK_STR(m.ask.id, "q");

    apply(&m, "sid=s\nopts=Go|Stop\n"); /* opts without state still asks */
    CHECK(m.ask.active && m.ask.n_opts == 2);
    CHECK(last(&m)->state == StateAsk);

    apply(&m, "sid=s\nstate=done\nopts=Go|Stop\n"); /* opts win over a non-ask state */
    CHECK(m.ask.active && m.ask.n_opts == 2);
    CHECK(last(&m)->state == StateAsk);

    apply(&m, "sid=s\nstate=ask\nopts=a||b\n"); /* an empty option is not a button */
    CHECK(m.ask.n_opts == 2);
    CHECK_STR(m.ask.opts[0], "a");
    CHECK_STR(m.ask.opts[1], "b");
    CHECK(m.ask.opt_index[0] == 0 && m.ask.opt_index[1] == 2);

    apply(&m, "sid=s\nstate=ask\nopts=a|\n"); /* trailing bar: nothing after it */
    CHECK(m.ask.n_opts == 1);
    CHECK_STR(m.ask.opts[0], "a");

    apply(&m, "sid=s\nstate=ask\nopts=|a\n"); /* leading bar: the empty first option is skipped */
    CHECK(m.ask.n_opts == 1);
    CHECK_STR(m.ask.opts[0], "a");
    CHECK(m.ask.opt_index[0] == 1);

    /* a new ask replaces the old one completely (cursor and id reset) */
    m.ask.cursor = 3;
    apply(&m, "sid=s\nstate=ask\nid=new\nopts=x\n");
    CHECK(m.ask.cursor == 0);
    CHECK_STR(m.ask.id, "new");
    CHECK(m.ask.n_opts == 1);
    CHECK_STR(m.ask.opts[1], ""); /* cleared */
}

/* ---------- remove and ask cancellation ------------------------------------------------ */

static void test_remove(void) {
    BridgeModel m;
    reset(&m);
    apply(&m, "sid=a\n");
    apply(&m, "sid=b\n");
    CHECK(session_count(&m) == 2);

    apply(&m, "sid=zzz\nop=remove\n"); /* unknown sid: nothing happens */
    CHECK(!m.last_removed);
    CHECK(m.last_sess == -1);
    CHECK(session_count(&m) == 2);

    apply(&m, "sid=a\nop=remove\n");
    CHECK(m.last_removed);
    CHECK(m.last_sess == -1);
    CHECK(session_count(&m) == 1);
    CHECK(session_find(&m, "a") == -1);
    CHECK(session_find(&m, "b") == 1);
    CHECK(!m.sessions[0].used);

    apply(&m, "sid=a\nop=remove\n"); /* second remove is a no-op */
    CHECK(!m.last_removed);
    CHECK(session_count(&m) == 1);

    apply(&m, "op=remove\nagent=claude\nproject=p\n"); /* remove by fallback sid */
    CHECK(!m.last_removed);
    apply(&m, "agent=claude\nproject=p\n");
    CHECK(session_count(&m) == 2);
    apply(&m, "op=remove\nagent=claude\nproject=p\n");
    CHECK(m.last_removed);
    CHECK(session_count(&m) == 1);

    apply(&m, "sid=b\nop=remove\nop=other\n"); /* a later op overrides */
    CHECK(!m.last_removed);
    CHECK(session_count(&m) == 1);
    CHECK(m.last_sess == 1);

    /* removed slot is reused by the next new session */
    apply(&m, "sid=c\n");
    CHECK(m.last_sess == 0);
}

static void test_ask_cancel(void) {
    BridgeModel m;
    reset(&m);

    /* removing the asking session cancels the ask */
    apply(&m, "sid=a\nstate=ask\nopts=y|n\n");
    CHECK(m.ask.active && m.ask.sess == 0);
    apply(&m, "sid=a\nop=remove\n");
    CHECK(!m.ask.active);

    /* removing another session keeps it */
    apply(&m, "sid=a\nstate=ask\nopts=y|n\n");
    apply(&m, "sid=b\n");
    apply(&m, "sid=b\nop=remove\n");
    CHECK(m.ask.active && m.ask.sess == 0);

    /* a non-ask message for the asking session cancels the ask */
    apply(&m, "sid=a\nstate=running\ntitle=moved on\n");
    CHECK(!m.ask.active);
    CHECK(last(&m)->state == StateRunning);

    /* a non-ask message for another session keeps it */
    apply(&m, "sid=a\nstate=ask\nopts=y|n\n");
    apply(&m, "sid=b\nstate=done\n");
    CHECK(m.ask.active && m.ask.sess == 0);
    CHECK(m.sessions[0].state == StateAsk);

    /* an ask from another session moves the ask there; the old one keeps its Ask badge */
    apply(&m, "sid=b\nstate=ask\nid=q2\nopts=1|2|3\n");
    CHECK(m.ask.active && m.ask.sess == 1);
    CHECK_STR(m.ask.id, "q2");
    CHECK(m.sessions[0].state == StateAsk);
    CHECK(m.sessions[1].state == StateAsk);

    /* a message with no state for the asking session also cancels it */
    apply(&m, "sid=b\ntitle=done thinking\n");
    CHECK(!m.ask.active);
}

/* ---------- eviction ----------------------------------------------------------------- */

static void test_eviction(void) {
    BridgeModel m;
    char msg[32];
    reset(&m);
    for(int i = 0; i < MAX_SESSIONS; i++) {
        snprintf(msg, sizeof(msg), "sid=s%d\n", i);
        apply(&m, msg);
        CHECK(m.last_sess == i);
    }
    CHECK(session_count(&m) == MAX_SESSIONS);
    CHECK(m.seq == MAX_SESSIONS);

    /* 9th: oldest (s0, seq 1) goes */
    apply(&m, "sid=s8\n");
    CHECK(session_count(&m) == MAX_SESSIONS);
    CHECK(m.last_sess == 0);
    CHECK_STR(m.sessions[0].sid, "s8");
    CHECK(session_find(&m, "s0") == -1);
    CHECK(session_find(&m, "s1") == 1);
    CHECK(m.sessions[0].seq == 9);

    /* touching s1 makes s2 the oldest */
    apply(&m, "sid=s1\ntitle=t\n");
    apply(&m, "sid=s9\n");
    CHECK(m.last_sess == 2);
    CHECK(session_find(&m, "s2") == -1);
    CHECK(session_find(&m, "s1") == 1);

    /* evicted slot is fully reset, not inheriting old fields */
    CHECK_STR(m.sessions[2].title, "");
    CHECK_STR(m.sessions[2].agent, "agent");
    CHECK_STR(m.sessions[2].project, "");

    /* the oldest session is never evicted while it has the active ask */
    reset(&m);
    apply(&m, "sid=a0\nstate=ask\nid=q\nopts=y|n\n"); /* seq 1, has the ask */
    for(int i = 1; i < MAX_SESSIONS; i++) {
        snprintf(msg, sizeof(msg), "sid=a%d\n", i);
        apply(&m, msg);
    }
    CHECK(m.ask.active && m.ask.sess == 0);
    apply(&m, "sid=a8\n");
    CHECK(m.last_sess == 1); /* a1 (seq 2) went instead */
    CHECK(session_find(&m, "a0") == 0);
    CHECK(session_find(&m, "a1") == -1);
    CHECK_STR(m.sessions[1].sid, "a8");
    CHECK(m.ask.active && m.ask.sess == 0);
    CHECK(m.sessions[0].state == StateAsk);
    CHECK(session_count(&m) == MAX_SESSIONS);

    /* and again: next oldest (a2) goes, ask still intact */
    apply(&m, "sid=a9\n");
    CHECK(m.last_sess == 2);
    CHECK(session_find(&m, "a0") == 0);
    CHECK(m.ask.active && m.ask.sess == 0);

    /* direct session_alloc on a full table picks the lowest seq */
    reset(&m);
    for(int i = 0; i < MAX_SESSIONS; i++) {
        snprintf(msg, sizeof(msg), "x%d", i);
        int slot = session_alloc(&m, msg);
        m.sessions[slot].seq = (uint32_t)(100 - i); /* slot 7 is the oldest */
    }
    int slot = session_alloc(&m, "new");
    CHECK(slot == 7);
    CHECK_STR(m.sessions[7].sid, "new");
    CHECK(m.sessions[7].seq == 0);
}

/* ---------- session helpers ------------------------------------------------------------ */

static void test_session_helpers(void) {
    BridgeModel m;
    reset(&m);
    CHECK(session_count(&m) == 0);
    CHECK(session_nth(&m, 0, OrderSlot) == -1);
    CHECK(session_find(&m, "") == -1);
    CHECK(session_ordinal(&m, 0, OrderSlot) == 0);

    apply(&m, "sid=a\n");
    apply(&m, "sid=b\n");
    apply(&m, "sid=c\n");
    apply(&m, "sid=b\nop=remove\n");
    CHECK(session_count(&m) == 2);
    CHECK(session_nth(&m, 0, OrderSlot) == 0);
    CHECK(session_nth(&m, 1, OrderSlot) == 2);
    CHECK(session_nth(&m, 2, OrderSlot) == -1);
    CHECK(session_nth(&m, -1, OrderSlot) == -1);
    CHECK(session_ordinal(&m, 0, OrderSlot) == 0);
    CHECK(session_ordinal(&m, 1, OrderSlot) == 2); /* unused slot: the count */
    CHECK(session_ordinal(&m, 2, OrderSlot) == 1);
    CHECK(session_ordinal(&m, MAX_SESSIONS, OrderSlot) == 2);
    CHECK(session_ordinal(&m, -1, OrderSlot) == 2);
    CHECK(session_find(&m, "a") == 0);
    CHECK(session_find(&m, "b") == -1);
    CHECK(session_find(&m, "c") == 2);
    CHECK(session_find(&m, "C") == -1);

    char dst[8];
    copy_field(dst, 4, "abcdefg", 7);
    CHECK_STR(dst, "abcd");
    copy_field(dst, 4, "ab", 2);
    CHECK_STR(dst, "ab");
    copy_field(dst, 4, "ab", 0);
    CHECK_STR(dst, "");
}

/* ---------- list order ---------------------------------------------------------------- */

/* session_nth and session_ordinal are inverses, the order lists every used slot once. */
static void check_order_consistent(const BridgeModel* m, SessionOrder order) {
    int count = session_count(m);
    for(int n = 0; n < count; n++) {
        int slot = session_nth(m, n, order);
        CHECK(slot >= 0 && slot < MAX_SESSIONS && m->sessions[slot].used);
        CHECK(session_ordinal(m, slot, order) == n);
    }
    CHECK(session_nth(m, count, order) == -1);
    CHECK(session_nth(m, -1, order) == -1);
    for(int slot = 0; slot < MAX_SESSIONS; slot++) {
        if(!m->sessions[slot].used) CHECK(session_ordinal(m, slot, order) == count);
    }
}

static void test_list_order(void) {
    BridgeModel m;
    reset(&m);
    apply(&m, "sid=a\nstate=done\n"); /* slot 0 */
    apply(&m, "sid=b\nstate=running\n"); /* slot 1 */
    apply(&m, "sid=c\nstate=idle\n"); /* slot 2 */
    apply(&m, "sid=d\nstate=failed\n"); /* slot 3 */
    apply(&m, "sid=e\nstate=ask\nopts=y|n\n"); /* slot 4, the newest */

    /* slot order: as first seen */
    for(int i = 0; i < 5; i++)
        CHECK(session_nth(&m, i, OrderSlot) == i);
    /* newest first: the last updated at the top */
    CHECK(session_nth(&m, 0, OrderNewest) == 4);
    CHECK(session_nth(&m, 4, OrderNewest) == 0);
    /* active first: ask, running, idle, failed, done */
    const int active[] = {4, 1, 2, 3, 0};
    for(int i = 0; i < 5; i++)
        CHECK(session_nth(&m, i, OrderActive) == active[i]);
    for(int o = 0; o < OrderCount; o++)
        check_order_consistent(&m, (SessionOrder)o);

    /* an update moves a session to the top of the newest order and keeps its slot */
    apply(&m, "sid=a\nstate=done\ntitle=again\n");
    CHECK(m.last_sess == 0);
    CHECK(session_nth(&m, 0, OrderNewest) == 0);
    CHECK(session_ordinal(&m, 4, OrderNewest) == 1);
    /* within one state the newest comes first */
    apply(&m, "sid=f\nstate=running\n"); /* slot 5 */
    CHECK(session_nth(&m, 1, OrderActive) == 5);
    CHECK(session_nth(&m, 2, OrderActive) == 1);
    /* a removed session leaves the orders consistent */
    apply(&m, "sid=c\nop=remove\n");
    for(int o = 0; o < OrderCount; o++)
        check_order_consistent(&m, (SessionOrder)o);
    CHECK(session_nth(&m, 0, OrderActive) == 4 && session_count(&m) == 5);
    /* an unknown order lists by slot */
    for(int i = 0; i < 5; i++)
        CHECK(session_nth(&m, i, (SessionOrder)77) == session_nth(&m, i, OrderSlot));
    /* empty */
    reset(&m);
    for(int o = 0; o < OrderCount; o++) {
        CHECK(session_nth(&m, 0, (SessionOrder)o) == -1);
        CHECK(session_ordinal(&m, 0, (SessionOrder)o) == 0);
    }
}

/* ---------- reply ---------------------------------------------------------------------- */

static void test_format_reply(void) {
    BridgeModel m;
    char out[128];
    reset(&m);

    memset(out, 'x', sizeof(out));
    CHECK(format_reply(&m, 0, out, sizeof(out)) == 0); /* no ask */
    CHECK(out[0] == 'x'); /* untouched */

    apply(&m, "sid=claude:demo\nstate=ask\nid=q1\nopts=Yes|No\n");

    int n = format_reply(&m, -1, out, sizeof(out));
    CHECK_STR(out, "id=q1\nsid=claude:demo\nindex=-1\nlabel=\n");
    CHECK(n == (int)strlen(out));

    n = format_reply(&m, 0, out, sizeof(out));
    CHECK_STR(out, "id=q1\nsid=claude:demo\nindex=0\nlabel=Yes\n");
    CHECK(n == (int)strlen(out));

    n = format_reply(&m, 1, out, sizeof(out));
    CHECK_STR(out, "id=q1\nsid=claude:demo\nindex=1\nlabel=No\n");
    CHECK(n == (int)strlen(out));

    n = format_reply(&m, 2, out, sizeof(out)); /* >= n_opts counts as dismissed */
    CHECK_STR(out, "id=q1\nsid=claude:demo\nindex=-1\nlabel=\n");
    CHECK(n == (int)strlen(out));

    n = format_reply(&m, 200, out, sizeof(out));
    CHECK_STR(out, "id=q1\nsid=claude:demo\nindex=-1\nlabel=\n");

    CHECK(m.ask.active); /* format_reply is pure */
    CHECK(m.sessions[0].state == StateAsk);

    /* clamped length when the buffer is small */
    n = format_reply(&m, 0, out, 10);
    CHECK(n == 9);
    CHECK(out[9] == 0);
    CHECK(!strncmp(out, "id=q1\nsid", 9));
    n = format_reply(&m, 0, out, 1);
    CHECK(n == 0);
    CHECK(out[0] == 0);
    out[0] = 'x';
    CHECK(format_reply(&m, 0, out, 0) == 0);
    CHECK(out[0] == 'x');

    /* every field at max length still fits 128 bytes */
    static char msg[512];
    char sid[SID_LEN + 1], id[ID_LEN + 1], opt[OPT_LEN + 1];
    memset(sid, 'S', SID_LEN);
    sid[SID_LEN] = 0;
    memset(id, 'I', ID_LEN);
    id[ID_LEN] = 0;
    memset(opt, 'L', OPT_LEN);
    opt[OPT_LEN] = 0;
    snprintf(
        msg,
        sizeof(msg),
        "sid=%s\nstate=ask\nid=%s\nopts=%s|%s|%s|%s\n",
        sid,
        id,
        opt,
        opt,
        opt,
        opt);
    reset(&m);
    apply(&m, msg);
    CHECK(m.ask.n_opts == 4);
    n = format_reply(&m, 3, out, sizeof(out));
    char want[160];
    snprintf(want, sizeof(want), "id=%s\nsid=%s\nindex=3\nlabel=%s\n", id, sid, opt);
    CHECK_STR(out, want);
    CHECK(n == (int)strlen(want));
    CHECK(n < 128);
    CHECK(n == 3 + ID_LEN + 1 + 4 + SID_LEN + 1 + 7 + 1 + 6 + OPT_LEN + 1); /* 112 */
    n = format_reply(&m, -1, out, sizeof(out)); /* dismissed: "index=-1" but an empty label */
    CHECK(n == 3 + ID_LEN + 1 + 4 + SID_LEN + 1 + 8 + 1 + 6 + 1); /* 89 */
    CHECK(n == (int)strlen(out));
}

static void test_apply_reply(void) {
    BridgeModel m;
    reset(&m);

    apply_reply(&m, 0); /* no ask: nothing to do */
    CHECK(m.seq == 0);

    apply(&m, "sid=s\nstate=ask\nid=q1\ntitle=Q\nbody=B\nopts=Yes|No\n");
    uint32_t seq = m.seq;
    apply_reply(&m, 1);
    CHECK(!m.ask.active);
    CHECK(m.sessions[0].state == StateRunning);
    CHECK_STR(m.sessions[0].title, "Answered");
    CHECK_STR(m.sessions[0].body, "No");
    CHECK(m.sessions[0].seq == seq + 1);
    CHECK(m.seq == seq + 1);

    apply(&m, "sid=s\nstate=ask\nopts=Yes|No\n");
    apply_reply(&m, -1);
    CHECK(!m.ask.active);
    CHECK_STR(m.sessions[0].title, "Dismissed");
    CHECK_STR(m.sessions[0].body, "Back pressed");

    apply(&m, "sid=s\nstate=ask\nopts=Yes|No\n");
    apply_reply(&m, 2); /* out of range counts as dismissed */
    CHECK_STR(m.sessions[0].title, "Dismissed");

    /* format then apply: the usual order in the app */
    apply(&m, "sid=s\nstate=ask\nid=q9\nopts=A|B|C\n");
    char out[128];
    int n = format_reply(&m, 2, out, sizeof(out));
    apply_reply(&m, 2);
    CHECK_STR(out, "id=q9\nsid=s\nindex=2\nlabel=C\n");
    CHECK(n == (int)strlen(out));
    CHECK_STR(m.sessions[0].body, "C");
    CHECK(format_reply(&m, 2, out, sizeof(out)) == 0); /* ask is gone */
}

/* ---------- wrapping ------------------------------------------------------------------- */

#define WRAP_MAX_LINES 8

typedef struct {
    char lines[WRAP_MAX_LINES][WRAP_LINE_CAP];
    int n;
    int measures;
} WrapOut;

/* Fixed-width font: 6 px per byte. */
static uint16_t measure6(void* ctx, const char* s) {
    WrapOut* o = ctx;
    o->measures++;
    return (uint16_t)(6 * strlen(s));
}

static void emit_line(void* ctx, uint8_t index, const char* line) {
    WrapOut* o = ctx;
    if(index < WRAP_MAX_LINES) {
        strcpy(o->lines[index], line);
        o->n = index + 1;
    }
}

static int wrap(WrapOut* o, const char* text, uint16_t w, uint8_t max_lines) {
    memset(o, 0, sizeof(*o));
    uint8_t n = wrap_text(text, w, max_lines, measure6, emit_line, o);
    CHECK(n == o->n || (n == 0 && o->n == 0));
    return n;
}

static void test_wrap(void) {
    WrapOut o;

    CHECK(wrap(&o, "", 60, 4) == 0);
    CHECK(wrap(&o, "hello", 60, 0) == 0);

    CHECK(wrap(&o, "hello", 60, 4) == 1);
    CHECK_STR(o.lines[0], "hello");

    CHECK(wrap(&o, "hello world foo", 60, 4) == 2); /* 10 chars per line */
    CHECK_STR(o.lines[0], "hello");
    CHECK_STR(o.lines[1], "world foo");

    CHECK(wrap(&o, "ab cd ef gh", 30, 4) == 2); /* 5 chars: "ab cd" fits exactly */
    CHECK_STR(o.lines[0], "ab cd");
    CHECK_STR(o.lines[1], "ef gh");

    CHECK(wrap(&o, "a b c d e", 6, 2) == 2); /* max_lines caps */
    CHECK_STR(o.lines[0], "a");
    CHECK_STR(o.lines[1], "b");

    CHECK(wrap(&o, "one\ntwo three", 600, 4) == 2); /* explicit newline */
    CHECK_STR(o.lines[0], "one");
    CHECK_STR(o.lines[1], "two three");

    CHECK(wrap(&o, "one\n\ntwo", 600, 4) == 2); /* consecutive newlines collapse */
    CHECK_STR(o.lines[0], "one");
    CHECK_STR(o.lines[1], "two");

    CHECK(wrap(&o, "\nx", 600, 4) == 2); /* leading newline gives an empty first line */
    CHECK_STR(o.lines[0], "");
    CHECK_STR(o.lines[1], "x");

    CHECK(wrap(&o, "a\nb\nc", 600, 2) == 2); /* newline at the line cap stops */
    CHECK_STR(o.lines[0], "a");
    CHECK_STR(o.lines[1], "b");

    CHECK(wrap(&o, "end\n", 600, 4) == 1); /* trailing newline adds nothing */
    CHECK_STR(o.lines[0], "end");

    CHECK(wrap(&o, "   spaced   out   ", 600, 4) == 1); /* leading/trailing spaces */
    CHECK_STR(o.lines[0], "spaced out");

    /* a word wider than the line is cut to what fits, the rest continues */
    CHECK(wrap(&o, "abcdefghij", 30, 4) == 2);
    CHECK_STR(o.lines[0], "abcde");
    CHECK_STR(o.lines[1], "fghij");

    CHECK(wrap(&o, "abcdefghijkl", 30, 4) == 3);
    CHECK_STR(o.lines[0], "abcde");
    CHECK_STR(o.lines[1], "fghij");
    CHECK_STR(o.lines[2], "kl");

    CHECK(wrap(&o, "x", 1, 4) == 1); /* width too small for one char: still one char per line */
    CHECK_STR(o.lines[0], "x");
    CHECK(wrap(&o, "xyz", 1, 4) == 3);
    CHECK_STR(o.lines[2], "z");

    /* a word longer than WRAP_WORD_MAX is cut at 40, the rest is treated as the next word */
    char longword[64];
    memset(longword, 'w', 50);
    longword[50] = 0;
    CHECK(wrap(&o, longword, 6 * 100, 4) == 1);
    CHECK(strlen(o.lines[0]) == 51); /* 40 + ' ' + 10 */
    CHECK(o.lines[0][40] == ' ');
    CHECK(o.lines[0][41] == 'w');

    memset(longword, 'w', 45);
    longword[45] = 0;
    CHECK(wrap(&o, longword, 6 * 42, 4) == 2); /* 40 fits, "40 + ' ' + 5" does not */
    CHECK(strlen(o.lines[0]) == 40);
    CHECK_STR(o.lines[1], "wwwww");

    /* overflow guard: line (30) + ' ' + word (35) + NUL > 64 flushes even if it would fit */
    char text[128];
    memset(text, 'a', 30);
    text[30] = ' ';
    memset(text + 31, 'b', 35);
    text[66] = 0;
    CHECK(wrap(&o, text, 6000, 4) == 2);
    CHECK(strlen(o.lines[0]) == 30);
    CHECK(strlen(o.lines[1]) == 35);
    CHECK(o.lines[1][0] == 'b');

    /* cl >= 62 guard: 30 + ' ' + 31 = 62 flushes; 30 + ' ' + 30 = 61 joins */
    memset(text, 'a', 30);
    text[30] = ' ';
    memset(text + 31, 'b', 31);
    text[62] = 0;
    CHECK(wrap(&o, text, 6000, 4) == 2);
    CHECK(strlen(o.lines[0]) == 30);
    CHECK(strlen(o.lines[1]) == 31);

    memset(text, 'a', 30);
    text[30] = ' ';
    memset(text + 31, 'b', 30);
    text[61] = 0;
    CHECK(wrap(&o, text, 6000, 4) == 1);
    CHECK(strlen(o.lines[0]) == 61);

    /* three joined words that never exceed the buffer: 20 + 1 + 20 + 1 + 19 = 61 */
    memset(text, 'a', 20);
    text[20] = ' ';
    memset(text + 21, 'b', 20);
    text[41] = ' ';
    memset(text + 42, 'c', 19);
    text[61] = 0;
    CHECK(wrap(&o, text, 6000, 4) == 1);
    CHECK(strlen(o.lines[0]) == 61);

    /* a body at BODY_LEN with a tiny width: at most max_lines lines, never more */
    char body[BODY_LEN + 1];
    for(int i = 0; i < BODY_LEN; i++)
        body[i] = (i % 7 == 6) ? ' ' : (char)('a' + i % 26);
    body[BODY_LEN] = 0;
    CHECK(wrap(&o, body, 12, 4) == 4);
    for(int i = 0; i < 4; i++)
        CHECK(strlen(o.lines[i]) <= 2);
    CHECK(wrap(&o, body, 6 * 100, 3) == 3);
}

/* ---------- fuzz ----------------------------------------------------------------------- */

/* Every byte printable ASCII (or '\n' when newline_ok). */
static bool printable(const char* s, bool newline_ok) {
    for(const unsigned char* c = (const unsigned char*)s; *c; c++) {
        if(*c == '\n' && newline_ok) continue;
        if(*c < 0x20 || *c > 0x7E) return false;
    }
    return true;
}

static void check_invariants(const BridgeModel* m) {
    int count = session_count(m);
    CHECK(count >= 0 && count <= MAX_SESSIONS);
    CHECK(m->last_sess >= -1 && m->last_sess < MAX_SESSIONS);
    if(m->last_sess >= 0) CHECK(m->sessions[m->last_sess].used);
    for(int i = 0; i < MAX_SESSIONS; i++) {
        const Session* s = &m->sessions[i];
        if(!s->used) continue;
        CHECK(strlen(s->sid) <= SID_LEN);
        CHECK(strlen(s->agent) <= AGENT_LEN);
        CHECK(strlen(s->project) <= PROJECT_LEN);
        CHECK(strlen(s->title) <= TITLE_LEN);
        CHECK(strlen(s->body) <= BODY_LEN);
        CHECK(strlen(s->meta) <= META_LEN);
        for(const unsigned char* c = (const unsigned char*)s->meta; *c; c++)
            CHECK(*c >= 0x20 && *c <= 0x7E);
        /* tab keys: in range or TAB_NONE, strings bounded and printable */
        CHECK(s->ctx_pct == TAB_NONE || (s->ctx_pct >= 0 && s->ctx_pct <= CTX_PCT_MAX));
        CHECK(s->turns == TAB_NONE || (s->turns >= 0 && s->turns <= TURNS_MAX));
        CHECK(s->subn == TAB_NONE || (s->subn >= 0 && s->subn <= SUBN_MAX));
        CHECK(strlen(s->model) <= MODEL_LEN);
        CHECK(printable(s->model, false));
        CHECK(s->plan5h == TAB_NONE || (s->plan5h >= 0 && s->plan5h <= PLAN_PCT_MAX));
        CHECK(s->plan7d == TAB_NONE || (s->plan7d >= 0 && s->plan7d <= PLAN_PCT_MAX));
        CHECK(strlen(s->cost) <= COST_LEN);
        CHECK(printable(s->cost, false));
        CHECK(s->n_subs <= MAX_SUBS);
        for(int k = 0; k < MAX_SUBS; k++) {
            CHECK(strlen(s->subs[k]) <= SUB_LEN);
            CHECK(printable(s->subs[k], false));
            /* names fill subs[0..n_subs) and are never empty or padded; the rest is empty */
            if(k < s->n_subs) {
                size_t l = strlen(s->subs[k]);
                CHECK(l > 0 && s->subs[k][0] != ' ' && s->subs[k][l - 1] != ' ');
            } else {
                CHECK(s->subs[k][0] == 0);
            }
        }
        CHECK(s->n_subdone <= MAX_SUBDONE);
        for(int k = 0; k < MAX_SUBDONE; k++) {
            CHECK(strlen(s->subdone[k]) <= SUBDONE_LEN);
            CHECK(printable(s->subdone[k], true));
            /* entries fill subdone[0..n_subdone), never empty, never starting or ending blank */
            if(k < s->n_subdone) {
                size_t l = strlen(s->subdone[k]);
                CHECK(l > 0);
                if(l > 0) {
                    CHECK(s->subdone[k][0] != ' ' && s->subdone[k][0] != '\n');
                    CHECK(s->subdone[k][l - 1] != ' ' && s->subdone[k][l - 1] != '\n');
                }
            } else {
                CHECK(s->subdone[k][0] == 0);
            }
        }
        CHECK(s->state >= StateIdle && s->state <= StateFailed);
        CHECK(s->seq <= m->seq);
    }
    /* the Launch answers: bounded, printable, names packed */
    CHECK(m->last_launch <= LaunchMsgResult);
    if(m->last_launch) CHECK(m->last_sess == -1 && !m->last_browse);
    CHECK(m->launches.n <= LAUNCH_MAX);
    for(unsigned i = 0; i < LAUNCH_MAX; i++) {
        CHECK(strlen(m->launches.names[i]) <= LAUNCH_NAME_LEN);
        CHECK(strlen(m->launches.next[i]) <= LAUNCH_NEXT_LEN);
        CHECK(strlen(m->launches.desc[i]) <= LAUNCH_DESC_LEN);
        CHECK(printable(m->launches.names[i], false) && printable(m->launches.next[i], false));
        CHECK(printable(m->launches.desc[i], false));
        CHECK((i < m->launches.n) == (m->launches.names[i][0] != 0));
        if(i >= m->launches.n) CHECK(m->launches.desc[i][0] == 0);
    }
    CHECK(strlen(m->launched.name) <= LAUNCH_NAME_LEN && printable(m->launched.name, false));
    CHECK(strlen(m->launched.note) <= LAUNCH_NOTE_LEN && printable(m->launched.note, false));
    if(m->ask.active) {
        CHECK(m->ask.sess < MAX_SESSIONS);
        CHECK(m->sessions[m->ask.sess].used);
        CHECK(m->sessions[m->ask.sess].state == StateAsk);
        CHECK(m->ask.n_opts >= 1 && m->ask.n_opts <= MAX_OPTS);
        CHECK(strlen(m->ask.id) <= ID_LEN);
        for(int i = 0; i < m->ask.n_opts; i++)
            CHECK(strlen(m->ask.opts[i]) <= OPT_LEN);
    }
}

static uint8_t wrap_count_only_lines;
static void emit_count(void* ctx, uint8_t index, const char* line) {
    (void)ctx;
    CHECK(strlen(line) < WRAP_LINE_CAP);
    CHECK(index == wrap_count_only_lines);
    wrap_count_only_lines++;
}

static uint16_t measure_fuzz(void* ctx, const char* s) {
    (void)ctx;
    return (uint16_t)(5 * strlen(s));
}

static void fuzz_round(BridgeModel* m, const unsigned char* buf, size_t len) {
    apply_message(m, (const char*)buf, len);
    check_invariants(m);
    CHECK((m->last_tab_bad & ~m->last_tab_keys) == 0);

    char tabs[TAB_DESC_LEN];
    size_t tn = describe_tab_keys(m, tabs, sizeof(tabs));
    CHECK(tn < sizeof(tabs) && strlen(tabs) == tn);
    CHECK(printable(tabs, false));
    size_t small_cap = (size_t)(rand() % 12) + 1;
    char small[12];
    size_t sn = describe_tab_keys(m, small, small_cap);
    CHECK(sn < small_cap && strlen(small) == sn);

    char out[128];
    int n = format_reply(m, (rand() % 7) - 1, out, sizeof(out));
    CHECK(n >= 0 && n < (int)sizeof(out));
    if(n > 0) CHECK((int)strlen(out) == n);

    if(rand() % 5 == 0) {
        apply_reply(m, (rand() % 7) - 1);
        check_invariants(m);
    }
    if(m->last_sess >= 0 && rand() % 3 == 0) {
        wrap_count_only_lines = 0;
        uint8_t max_lines = (uint8_t)(rand() % 6);
        uint8_t lines = wrap_text(
            m->sessions[m->last_sess].body,
            (uint16_t)(rand() % 200),
            max_lines,
            measure_fuzz,
            emit_count,
            NULL);
        CHECK(lines <= max_lines);
        CHECK(lines == wrap_count_only_lines);
    }
    if(m->last_sess >= 0 && rand() % 3 == 0) { /* the Subs tab wraps each finished entry */
        const Session* s = &m->sessions[m->last_sess];
        for(int k = 0; k < s->n_subdone; k++) {
            wrap_count_only_lines = 0;
            uint8_t max_lines = (uint8_t)(rand() % 12);
            uint8_t lines = wrap_text(
                s->subdone[k], (uint16_t)(rand() % 200), max_lines, measure_fuzz, emit_count, NULL);
            CHECK(lines <= max_lines);
            CHECK(lines == wrap_count_only_lines);
        }
    }
    if(rand() % 4 == 0) { /* every list order stays a permutation of the used slots */
        check_order_consistent(m, (SessionOrder)(rand() % OrderCount));
    }
}

static void test_fuzz(void) {
    static const char alphabet[] =
        "sid=agent=project=state=title=body=id=opts=op=remove\n|\\n:askdone"
        "failedrunningAZaz09 \n\n==|";
    static unsigned char buf[600];
    BridgeModel m;

    srand(20251107u);

    /* purely random bytes */
    reset(&m);
    for(int it = 0; it < 2000; it++) {
        size_t len = (size_t)(rand() % 601);
        for(size_t i = 0; i < len; i++)
            buf[i] = (unsigned char)(rand() % 256);
        fuzz_round(&m, buf, len);
    }

    /* protocol-shaped random bytes, to reach the parsing, ask and eviction paths */
    reset(&m);
    for(int it = 0; it < 2000; it++) {
        size_t len = (size_t)(rand() % 601);
        for(size_t i = 0; i < len; i++) {
            buf[i] = (rand() % 8 == 0) ? (unsigned char)(rand() % 256) :
                                         (unsigned char)alphabet[rand() % (sizeof(alphabet) - 1)];
        }
        fuzz_round(&m, buf, len);
    }

    /* tab keys: numbers near and past their ranges, long and odd strings, '|' and escapes */
    static const char tab_alphabet[] =
        "ctx_pct=model=turns=subs=subn=subdone=plan5h=plan7d=cost=$ev=tool\nev=task\nsid=a\nsid=b\nop=remove\n"
        "0123456789 9999 100 101 -1 +5 |||\\n\n\n= xyZ";
    reset(&m);
    for(int it = 0; it < 4000; it++) {
        size_t len = (size_t)(rand() % 601);
        for(size_t i = 0; i < len; i++) {
            buf[i] = (rand() % 10 == 0) ?
                         (unsigned char)(rand() % 256) :
                         (unsigned char)tab_alphabet[rand() % (sizeof(tab_alphabet) - 1)];
        }
        fuzz_round(&m, buf, len);
    }

    /* the Launch answers: the two ops with their keys, lists of odd lengths, stray bytes */
    static const char launch_alphabet[] =
        "op=launchlist\nop=launched\nitems=next=run=desc=name=note=ok=1\n0|1|||09:00|Mon |in 5m|-|"
        "nightly|review|\n\n= sid=a\nop=remove\n";
    reset(&m);
    for(int it = 0; it < 4000; it++) {
        size_t len = (size_t)(rand() % 601);
        for(size_t i = 0; i < len; i++) {
            buf[i] = (rand() % 12 == 0) ?
                         (unsigned char)(rand() % 256) :
                         (unsigned char)launch_alphabet[rand() % (sizeof(launch_alphabet) - 1)];
        }
        if(rand() % 2) memcpy(buf, "op=launchlist\n", len < 14 ? len : 14);
        fuzz_round(&m, buf, len);
    }

    /* whole well-formed tab lines with random values, so every key lands often */
    static const char* const tab_keys[] = {
        "ctx_pct",
        "model",
        "turns",
        "subs",
        "subn",
        "subdone",
        "plan5h",
        "plan7d",
        "cost",
        "tok",
        "cwd",
        "reset5h",
        "reset7d"};
    const int n_tab_keys = (int)(sizeof(tab_keys) / sizeof(tab_keys[0]));
    reset(&m);
    for(int it = 0; it < 4000; it++) {
        size_t n =
            (size_t)snprintf((char*)buf, sizeof(buf), "sid=s%d\n", rand() % (MAX_SESSIONS + 3));
        int lines = rand() % 8;
        for(int l = 0; l < lines && n + 80 < sizeof(buf); l++) {
            n += (size_t)snprintf(
                (char*)buf + n, sizeof(buf) - n, "%s=", tab_keys[rand() % n_tab_keys]);
            int vlen = rand() % 70;
            for(int k = 0; k < vlen; k++) {
                int r = rand() % 10;
                buf[n++] = r < 4 ? (unsigned char)('0' + rand() % 10) :
                           r < 5 ? '|' :
                           r < 6 ? ' ' :
                           r < 7 ? '\\' :
                           r < 8 ? (unsigned char)(rand() % 256) :
                                   (unsigned char)('a' + rand() % 26);
            }
            buf[n++] = '\n';
        }
        if(rand() % 9 == 0) n += (size_t)snprintf((char*)buf + n, sizeof(buf) - n, "op=remove\n");
        fuzz_round(&m, buf, n);
    }
}

/* ---------- main ----------------------------------------------------------------------- */

static void test_quiet(void) {
    BridgeModel m;
    memset(&m, 0, sizeof(m));
    apply_message(&m, "sid=a:b\nquiet=1\ntitle=x\n", 23);
    CHECK(m.last_quiet == true);
    apply_message(&m, "sid=a:b\ntitle=y\n", 15);
    CHECK(m.last_quiet == false);
    apply_message(&m, "sid=a:b\nquiet=0\n", 16);
    CHECK(m.last_quiet == false);
}

static void test_night(void) {
    BridgeModel m;
    memset(&m, 0, sizeof(m));
    CHECK(m.night == false);
    apply_message(&m, "sid=a:b\nnight=1\ntitle=x\n", 25);
    CHECK(m.night == true);
    apply_message(&m, "sid=a:b\ntitle=y\n", 15); /* sticky: a message without the key keeps it */
    CHECK(m.night == true);
    apply_message(&m, "sid=a:b\nnight=0\n", 16);
    CHECK(m.night == false);
}

static void test_meta(void) {
    BridgeModel m;
    memset(&m, 0, sizeof(m));
    const char* msg1 = "sid=a:b\ntitle=x\nmeta=ctx 48k out 2.1k\n";
    apply_message(&m, msg1, strlen(msg1));
    CHECK(m.last_sess >= 0);
    CHECK_STR(m.sessions[m.last_sess].meta, "ctx 48k out 2.1k");

    /* absent key keeps the previous value */
    const char* msg2 = "sid=a:b\ntitle=y\n";
    apply_message(&m, msg2, strlen(msg2));
    CHECK_STR(m.sessions[m.last_sess].meta, "ctx 48k out 2.1k");

    /* exactly META_LEN chars kept from a long value */
    char big[160];
    strcpy(big, "sid=a:b\nmeta=");
    size_t at = strlen(big);
    for(int i = 0; i < 100; i++)
        big[at + i] = 'A' + (i % 26);
    big[at + 100] = '\n';
    big[at + 101] = 0;
    apply_message(&m, big, strlen(big));
    CHECK(strlen(m.sessions[m.last_sess].meta) == META_LEN);
    CHECK(
        m.sessions[m.last_sess].meta[0] == 'A' &&
        m.sessions[m.last_sess].meta[META_LEN - 1] == 'A' + ((META_LEN - 1) % 26));

    /* empty value clears */
    const char* msg3 = "sid=a:b\nmeta=\n";
    apply_message(&m, msg3, strlen(msg3));
    CHECK_STR(m.sessions[m.last_sess].meta, "");

    /* control bytes, DEL, high bytes and tabs become '?' */
    char raw[64];
    strcpy(raw, "sid=a:b\nmeta=");
    at = strlen(raw);
    const unsigned char bad[] = {0x01, 0x1F, 0x7F, 0x80, 0xFF, '\t', 'o', 'k'};
    for(size_t i = 0; i < sizeof(bad); i++)
        raw[at + i] = (char)bad[i];
    raw[at + sizeof(bad)] = '\n';
    apply_message(&m, raw, at + sizeof(bad) + 1);
    CHECK_STR(m.sessions[m.last_sess].meta, "??????ok");

    /* NUL inside the value ends it like any other field */
    char nul[32];
    strcpy(nul, "sid=a:b\nmeta=ab");
    at = strlen(nul);
    nul[at] = 0;
    nul[at + 1] = 'z';
    nul[at + 2] = '\n';
    apply_message(&m, nul, at + 3);
    CHECK(strlen(m.sessions[m.last_sess].meta) <= META_LEN);

    /* remove drops it with the session */
    const char* rm = "op=remove\nsid=a:b\n";
    apply_message(&m, rm, strlen(rm));
    CHECK(m.last_removed);
    const char* again = "sid=a:b\ntitle=z\n";
    apply_message(&m, again, strlen(again));
    CHECK_STR(m.sessions[m.last_sess].meta, "");

    /* eviction of the oldest session resets the slot's meta */
    memset(&m, 0, sizeof(m));
    for(int i = 0; i < MAX_SESSIONS; i++) {
        char buf[64];
        snprintf(buf, sizeof(buf), "sid=s%d\nmeta=m%d\n", i, i);
        apply_message(&m, buf, strlen(buf));
    }
    int oldest = session_find(&m, "s0");
    CHECK(oldest >= 0);
    CHECK_STR(m.sessions[oldest].meta, "m0");
    const char* ninth = "sid=s8\ntitle=new\n";
    apply_message(&m, ninth, strlen(ninth));
    CHECK(session_find(&m, "s0") < 0);
    CHECK(m.last_sess == oldest);
    CHECK_STR(m.sessions[oldest].meta, "");

    /* missing meta on a fresh session draws nothing: empty string, never garbage */
    memset(&m, 0, sizeof(m));
    const char* plain = "sid=p\ntitle=t\n";
    apply_message(&m, plain, strlen(plain));
    CHECK_STR(m.sessions[m.last_sess].meta, "");
}

/* ---------- ignored lines (reported in the device log) ------------------------------ */

static void test_ignored_count(void) {
    BridgeModel m;
    reset(&m);
    apply(&m, "sid=a\ntitle=t\n");
    CHECK(m.last_ignored == 0);
    /* a line without '=' and an unknown key count; empty lines do not */
    apply(&m, "sid=a\ngarbage\n\nfrobnicate=1\ntitle=t\n\n");
    CHECK(m.last_ignored == 2);
    CHECK(m.last_sess >= 0);
    CHECK_STR(last(&m)->title, "t");
    /* reset on every message, removals included */
    apply(&m, "op=remove\nsid=a\nx\n");
    CHECK(m.last_ignored == 1);
    apply(&m, "sid=b\n");
    CHECK(m.last_ignored == 0);
    /* every known key is known */
    apply(
        &m,
        "op=show\nsid=c\nagent=x\nproject=p\nstate=done\ntitle=t\nbody=b\nid=i\nquiet=1\nmeta=m\n");
    CHECK(m.last_ignored == 0);
    apply(&m, "sid=c\nopts=A|B\n");
    CHECK(m.last_ignored == 0);
    /* saturates instead of wrapping */
    char big[2048];
    size_t used = 0;
    for(int i = 0; i < 400 && used + 3 < sizeof(big); i++) {
        big[used++] = 'x';
        big[used++] = '\n';
    }
    apply_message(&m, big, used);
    CHECK(m.last_ignored == UINT8_MAX);
}

/* ---------- tab keys (Stats, Agents, Reply) ------------------------------------------- */

static void test_parse_uint(void) {
    uint16_t v = 7;
    CHECK(parse_uint("0", 1, 100, &v) && v == 0);
    CHECK(parse_uint("100", 3, 100, &v) && v == 100);
    CHECK(parse_uint("007", 3, 100, &v) && v == 7);
    CHECK(parse_uint("0000000000000000000042", 22, 100, &v) && v == 42); /* zeros never overflow */
    CHECK(parse_uint("9999", 4, 9999, &v) && v == 9999);
    v = 7;
    CHECK(!parse_uint("101", 3, 100, &v) && v == 7);
    CHECK(!parse_uint("", 0, 100, &v) && v == 7);
    CHECK(!parse_uint("-1", 2, 100, &v) && v == 7);
    CHECK(!parse_uint("+5", 2, 100, &v) && v == 7);
    CHECK(!parse_uint(" 5", 2, 100, &v) && v == 7);
    CHECK(!parse_uint("5 ", 2, 100, &v) && v == 7);
    CHECK(!parse_uint("4.5", 3, 100, &v) && v == 7);
    CHECK(!parse_uint("5x", 2, 100, &v) && v == 7);
    CHECK(!parse_uint("10000", 5, 9999, &v) && v == 7);
    CHECK(!parse_uint("99999999999999999999999999", 26, 65535, &v) && v == 7); /* no wrap-around */
    CHECK(!parse_uint("4294967297", 10, 65535, &v) && v == 7);
    CHECK(parse_uint("5x", 1, 100, &v) && v == 5); /* only len bytes are read */
}

static void test_tab_numbers(void) {
    BridgeModel m;
    reset(&m);
    apply(&m, "sid=s\ntitle=t\n");
    Session* s = last(&m);
    CHECK(
        s->ctx_pct == TAB_NONE && s->turns == TAB_NONE &&
        s->subn == TAB_NONE); /* fresh: unknown */
    CHECK(m.last_tab_keys == 0 && m.last_tab_bad == 0);

    apply(&m, "sid=s\nctx_pct=48\nturns=12\nsubn=3\n");
    CHECK(s->ctx_pct == 48 && s->turns == 12 && s->subn == 3);
    CHECK(m.last_tab_keys == (TAB_KEY_CTX | TAB_KEY_TURNS | TAB_KEY_SUBN));
    CHECK(m.last_tab_bad == 0);

    /* edges */
    apply(&m, "sid=s\nctx_pct=0\nturns=0\nsubn=0\n");
    CHECK(s->ctx_pct == 0 && s->turns == 0 && s->subn == 0);
    apply(&m, "sid=s\nctx_pct=100\nturns=9999\nsubn=99\n");
    CHECK(s->ctx_pct == 100 && s->turns == 9999 && s->subn == 99);

    /* not a number: dropped, the previous value stays */
    const char* bad[] = {
        "-1", "", "abc", "5x", " 5", "5 ", "+5", "1e2", "4.5", "0x10", "999999999999"};
    for(size_t i = 0; i < sizeof(bad) / sizeof(bad[0]); i++) {
        char msg[96];
        snprintf(
            msg, sizeof(msg), "sid=s\nctx_pct=%s\nturns=%s\nsubn=%s\n", bad[i], bad[i], bad[i]);
        apply(&m, msg);
        CHECK(s->ctx_pct == 100 && s->turns == 9999 && s->subn == 99);
        CHECK(m.last_tab_bad == (TAB_KEY_CTX | TAB_KEY_TURNS | TAB_KEY_SUBN));
    }
    /* one past each range: dropped */
    apply(&m, "sid=s\nctx_pct=101\nturns=10000\nsubn=100\n");
    CHECK(s->ctx_pct == 100 && s->turns == 9999 && s->subn == 99);
    CHECK(m.last_tab_bad == (TAB_KEY_CTX | TAB_KEY_TURNS | TAB_KEY_SUBN));
    /* each range is its own: 101 is a fine turn count */
    apply(&m, "sid=s\nctx_pct=101\nturns=101\nsubn=101\n");
    CHECK(s->ctx_pct == 100 && s->turns == 101 && s->subn == 99);
    CHECK(m.last_tab_bad == (TAB_KEY_CTX | TAB_KEY_SUBN));
    apply(&m, "sid=s\nturns=9999\n");

    /* absent: kept, and nothing reported */
    apply(&m, "sid=s\ntitle=other\n");
    CHECK(s->ctx_pct == 100 && s->turns == 9999 && s->subn == 99);
    CHECK(m.last_tab_keys == 0);

    /* last value wins, a bad one included */
    apply(&m, "sid=s\nctx_pct=10\nctx_pct=20\n");
    CHECK(s->ctx_pct == 20 && m.last_tab_bad == 0);
    apply(&m, "sid=s\nctx_pct=30\nctx_pct=x\n");
    CHECK(s->ctx_pct == 20 && m.last_tab_bad == TAB_KEY_CTX);
    apply(&m, "sid=s\nctx_pct=x\nctx_pct=40\n");
    CHECK(s->ctx_pct == 40 && m.last_tab_bad == 0);

    /* the keys are known: never counted as ignored, bad values included */
    apply(&m, "sid=s\nctx_pct=x\nturns=1\nsubn=2\nmodel=m\nsubs=a\n");
    CHECK(m.last_ignored == 0);
    apply(&m, "sid=s\nreply=r\n"); /* reply is no longer a key: the answer travels as the body */
    CHECK(m.last_ignored == 1 && m.last_tab_keys == 0);
    /* names are exact */
    apply(&m, "sid=s\nctx=5\nctx_pct_=5\nCTX_PCT=5\nturn=5\nsub=5\n");
    CHECK(m.last_ignored == 5);
    CHECK(s->ctx_pct == 40 && m.last_tab_keys == 0);
}

static void test_tab_strings(void) {
    static char msg[4096];
    BridgeModel m;
    reset(&m);
    /* fill_message() sends sid=S, so every message here uses that sid */
    apply(&m, "sid=S\nmodel=opus 4.1\nsubs=explore|test-runner\n");
    Session* s = last(&m);
    CHECK_STR(s->model, "opus 4.1");
    CHECK(s->n_subs == 2);
    CHECK_STR(s->subs[0], "explore");
    CHECK_STR(s->subs[1], "test-runner");
    CHECK(m.last_tab_keys == (TAB_KEY_MODEL | TAB_KEY_SUBS));
    CHECK(m.last_tab_bad == 0);

    /* model: cut to MODEL_LEN; empty is dropped and keeps the old one */
    fill_message(msg, sizeof(msg), "model", 'M', 2000, "");
    apply(&m, msg);
    CHECK(m.last_sess >= 0 && last(&m) == s);
    CHECK(all_char(s->model, 'M', MODEL_LEN));
    apply(&m, "sid=S\nmodel=\n");
    CHECK(all_char(s->model, 'M', MODEL_LEN));
    CHECK(m.last_tab_bad == TAB_KEY_MODEL);
    apply(&m, "sid=S\nmodel=sonnet\n");
    CHECK_STR(s->model, "sonnet");

    /* body: cut at BODY_LEN characters after unescaping, so an escape at the limit survives */
    fill_message(msg, sizeof(msg), "body", 'R', BODY_LEN - 1, "");
    size_t n = strlen(msg);
    msg[n - 1] = '\\';
    msg[n] = 'n';
    msg[n + 1] = '\n';
    msg[n + 2] = 0;
    apply(&m, msg);
    CHECK(strlen(s->body) == BODY_LEN);
    CHECK(s->body[BODY_LEN - 1] == '\n');
    /* only backslash-n pairs turn into line breaks */
    apply(&m, "sid=S\nbody=\\n\\nx\\\\ny\\\n");
    CHECK_STR(s->body, "\n\nx\\\ny\\");

    /* subs: at most MAX_SUBS names, each cut to SUB_LEN, trimmed, empty ones skipped */
    apply(&m, "sid=S\nsubs=a|b|c|d|e|f\n");
    CHECK(s->n_subs == MAX_SUBS);
    CHECK_STR(s->subs[0], "a");
    CHECK_STR(s->subs[3], "d");
    apply(&m, "sid=S\nsubs=||a|| b |  |c|\n");
    CHECK(s->n_subs == 3);
    CHECK_STR(s->subs[0], "a");
    CHECK_STR(s->subs[1], "b");
    CHECK_STR(s->subs[2], "c");
    CHECK_STR(s->subs[3], ""); /* the old fourth name is gone */
    fill_message(msg, sizeof(msg), "subs", 'S', 2000, "");
    apply(&m, msg);
    CHECK(s->n_subs == 1);
    CHECK(all_char(s->subs[0], 'S', SUB_LEN));
    apply(&m, "sid=S\nsubs=explore-agent-1234567|x\n"); /* cut, then the next name */
    CHECK(s->n_subs == 2);
    CHECK_STR(s->subs[0], "explore-agent-12");
    CHECK_STR(s->subs[1], "x");
    apply(&m, "sid=S\nsubs=build and test  x\n"); /* the cut lands on spaces: trimmed after it */
    CHECK(s->n_subs == 1);
    CHECK_STR(s->subs[0], "build and test");
    apply(&m, "sid=S\nsubs=|\n"); /* nothing but separators clears */
    CHECK(s->n_subs == 0);
    apply(&m, "sid=S\nsubs=a\n");
    apply(&m, "sid=S\nsubs=\n"); /* empty clears */
    CHECK(s->n_subs == 0);
    CHECK_STR(s->subs[0], "");
    CHECK(m.last_tab_keys == TAB_KEY_SUBS && m.last_tab_bad == 0);
    /* many short names: only the first four are read */
    n = (size_t)snprintf(msg, sizeof(msg), "sid=S\nsubs=");
    for(int i = 0; i < 600; i++) {
        msg[n++] = 'n';
        msg[n++] = '|';
    }
    msg[n++] = '\n';
    apply_message(&m, msg, n);
    CHECK(s->n_subs == MAX_SUBS);
    for(int i = 0; i < MAX_SUBS; i++)
        CHECK_STR(s->subs[i], "n");

    /* sanitising: control bytes, DEL, high bytes, tab, NUL and a CR become '?' */
    const unsigned char raw_bytes[] = {0x01, 0x1F, 0x7F, 0x80, 0xFF, '\t', 0x00, 'o', 'k', '\r'};
    const char* keys[] = {"model", "subs"};
    for(int k = 0; k < 2; k++) {
        n = (size_t)snprintf(msg, sizeof(msg), "sid=S\n%s=", keys[k]);
        memcpy(msg + n, raw_bytes, sizeof(raw_bytes));
        n += sizeof(raw_bytes);
        msg[n++] = '\n';
        apply_message(&m, msg, n);
    }
    CHECK_STR(s->model, "???????ok?");
    CHECK(s->n_subs == 1);
    CHECK_STR(s->subs[0], "???????ok?");
}

static void test_tab_sticky(void) {
    BridgeModel m;
    reset(&m);
    apply(&m, "sid=s\nstate=running\nctx_pct=48\nmodel=opus\nturns=3\nsubs=a|b\nsubn=5\n");
    Session* s = last(&m);
    int slot = m.last_sess;

    /* a message without the keys (title and body replaced) keeps them all */
    apply(&m, "sid=s\nstate=done\ntitle=Done\nbody=ok\n");
    CHECK(m.last_sess == slot);
    CHECK(s->ctx_pct == 48 && s->turns == 3 && s->subn == 5);
    CHECK_STR(s->model, "opus");
    CHECK(s->n_subs == 2);

    /* other sessions do not see them */
    apply(&m, "sid=other\n");
    Session* o = last(&m);
    CHECK(o->ctx_pct == TAB_NONE && o->turns == TAB_NONE && o->subn == TAB_NONE);
    CHECK_STR(o->model, "");
    CHECK(o->n_subs == 0);

    /* a question carries them too, and answering keeps them */
    apply(&m, "sid=s\nstate=ask\nopts=y|n\nctx_pct=50\n");
    CHECK(m.ask.active && s->ctx_pct == 50);
    apply_reply(&m, 0);
    CHECK(s->ctx_pct == 50 && s->turns == 3);

    /* removing the session forgets them; the next message for the sid starts clean */
    apply(&m, "sid=s\nop=remove\nctx_pct=1\n");
    CHECK(m.last_removed && m.last_sess == -1);
    char tabs[TAB_DESC_LEN];
    CHECK(describe_tab_keys(&m, tabs, sizeof(tabs)) == 0 && tabs[0] == 0);
    apply(&m, "sid=s\n");
    s = last(&m);
    CHECK(s->ctx_pct == TAB_NONE && s->turns == TAB_NONE && s->subn == TAB_NONE);
    CHECK(s->n_subs == 0);

    /* eviction resets the slot */
    reset(&m);
    char msg[64];
    for(int i = 0; i < MAX_SESSIONS; i++) {
        snprintf(msg, sizeof(msg), "sid=s%d\nctx_pct=%d\nsubs=x\n", i, i);
        apply(&m, msg);
    }
    int oldest = session_find(&m, "s0");
    CHECK(oldest >= 0 && m.sessions[oldest].ctx_pct == 0);
    apply(&m, "sid=s8\n");
    CHECK(m.last_sess == oldest);
    CHECK(m.sessions[oldest].ctx_pct == TAB_NONE);
    CHECK(m.sessions[oldest].n_subs == 0);
}

static void test_subdone(void) {
    BridgeModel m;
    reset(&m);
    static char msg[1200];

    /* entries in order (the host sends the newest first), escapes become line breaks */
    apply(&m, "sid=S\nsubdone=Explore: Found 3 files.\\nAll in src.|Plan: Two steps.\n");
    Session* s = last(&m);
    CHECK(m.last_tab_keys == TAB_KEY_SUBDONE && m.last_tab_bad == 0);
    CHECK(s->n_subdone == 2);
    CHECK_STR(s->subdone[0], "Explore: Found 3 files.\nAll in src.");
    CHECK_STR(s->subdone[1], "Plan: Two steps.");
    CHECK_STR(s->subdone[2], "");
    CHECK(m.last_ignored == 0);

    /* at most MAX_SUBDONE; empty, blank and newline-only entries are skipped */
    apply(&m, "sid=S\nsubdone=a|b|c|d|e\n");
    CHECK(s->n_subdone == MAX_SUBDONE);
    CHECK_STR(s->subdone[0], "a");
    CHECK_STR(s->subdone[2], "c");
    apply(&m, "sid=S\nsubdone=|| x |   |\\n\\n| \\n y \\n |\n");
    CHECK(s->n_subdone == 2);
    CHECK_STR(s->subdone[0], "x");
    CHECK_STR(s->subdone[1], "y");
    CHECK_STR(s->subdone[2], ""); /* the old third entry is gone */

    /* each entry is cut at SUBDONE_LEN raw bytes, then the next one starts after its '|' */
    size_t n = (size_t)snprintf(msg, sizeof(msg), "sid=S\nsubdone=");
    for(int i = 0; i < 500; i++)
        msg[n++] = 'L';
    n += (size_t)snprintf(msg + n, sizeof(msg) - n, "|next\n");
    apply_message(&m, msg, n);
    CHECK(s->n_subdone == 2);
    CHECK(all_char(s->subdone[0], 'L', SUBDONE_LEN));
    CHECK_STR(s->subdone[1], "next");

    /* a cut that lands on spaces is trimmed after it; an escape counts two bytes before the cut */
    n = (size_t)snprintf(msg, sizeof(msg), "sid=S\nsubdone=");
    for(int i = 0; i < SUBDONE_LEN - 4; i++)
        msg[n++] = 'w';
    n += (size_t)snprintf(msg + n, sizeof(msg) - n, "\\n       tail\n");
    apply_message(&m, msg, n);
    CHECK(s->n_subdone == 1);
    CHECK(strlen(s->subdone[0]) == SUBDONE_LEN - 4); /* the line break and the spaces trimmed */

    /* three full entries: the largest value the host sends */
    n = (size_t)snprintf(msg, sizeof(msg), "sid=S\nsubdone=");
    for(int e = 0; e < MAX_SUBDONE; e++) {
        for(int i = 0; i < SUBDONE_LEN; i++)
            msg[n++] = (char)('a' + e);
        msg[n++] = e + 1 < MAX_SUBDONE ? '|' : '\n';
    }
    apply_message(&m, msg, n);
    CHECK(s->n_subdone == MAX_SUBDONE);
    for(int e = 0; e < MAX_SUBDONE; e++)
        CHECK(all_char(s->subdone[e], (char)('a' + e), SUBDONE_LEN));

    /* sticky: a message without the key keeps the list; other sessions start empty */
    apply(&m, "sid=S\ntitle=t\nbody=b\nsubs=x\n");
    CHECK(s->n_subdone == MAX_SUBDONE);
    apply(&m, "sid=other\n");
    CHECK(last(&m)->n_subdone == 0 && last(&m)->subdone[0][0] == 0);

    /* empty or separators only clears */
    apply(&m, "sid=S\nsubdone=\n");
    s = &m.sessions[session_find(&m, "S")];
    CHECK(s->n_subdone == 0);
    for(int e = 0; e < MAX_SUBDONE; e++)
        CHECK_STR(s->subdone[e], "");
    apply(&m, "sid=S\nsubdone=a\n");
    apply(&m, "sid=S\nsubdone=|||\n");
    CHECK(s->n_subdone == 0);

    /* sanitising: control bytes, DEL, high bytes, tab, NUL and a CR become '?'; a raw newline
     * cannot reach it (it ends the line) */
    const unsigned char raw_bytes[] = {0x01, 0x1F, 0x7F, 0x80, 0xFF, '\t', 0x00, 'o', 'k', '\r'};
    n = (size_t)snprintf(msg, sizeof(msg), "sid=S\nsubdone=");
    memcpy(msg + n, raw_bytes, sizeof(raw_bytes));
    n += sizeof(raw_bytes);
    msg[n++] = '\n';
    apply_message(&m, msg, n);
    CHECK(s->n_subdone == 1);
    CHECK_STR(s->subdone[0], "???????ok?");

    /* a question, its answer, remove and eviction */
    apply(&m, "sid=S\nsubdone=Explore: done\n");
    apply(&m, "sid=S\nstate=ask\nopts=y|n\n");
    apply_reply(&m, 0);
    CHECK(s->n_subdone == 1);
    CHECK_STR(s->subdone[0], "Explore: done");
    apply(&m, "sid=S\nop=remove\nsubdone=x\n");
    CHECK(m.last_removed);
    apply(&m, "sid=S\n");
    CHECK(last(&m)->n_subdone == 0 && last(&m)->subdone[0][0] == 0);
    reset(&m);
    char line[64];
    for(int i = 0; i < MAX_SESSIONS; i++) {
        snprintf(line, sizeof(line), "sid=s%d\nsubdone=r%d\n", i, i);
        apply(&m, line);
    }
    int oldest = session_find(&m, "s0");
    CHECK(oldest >= 0 && m.sessions[oldest].n_subdone == 1);
    apply(&m, "sid=s8\n");
    CHECK(m.last_sess == oldest && m.sessions[oldest].n_subdone == 0);
    CHECK_STR(m.sessions[oldest].subdone[0], "");

    /* the log suffix */
    char out[TAB_DESC_LEN];
    apply(&m, "sid=s8\nsubdone=a|b\n");
    describe_tab_keys(&m, out, sizeof(out));
    CHECK_STR(out, " subdone=2");
    apply(&m, "sid=s8\nsubdone=\nmodel=m\n");
    describe_tab_keys(&m, out, sizeof(out));
    CHECK_STR(out, " subdone=0 model=m");
}

static void test_msg_ev(void) {
    BridgeModel m;
    reset(&m);
    CHECK(parse_msg_ev("tool", 4) == MsgEvTool);
    CHECK(parse_msg_ev("task", 4) == MsgEvTask);
    CHECK(parse_msg_ev("subagent", 8) == MsgEvSubagent);
    CHECK(parse_msg_ev("subagent_done", 13) == MsgEvSubagentDone);
    CHECK(parse_msg_ev("session", 7) == MsgEvSession);
    CHECK(parse_msg_ev("tools", 5) == MsgEvNone);
    CHECK(parse_msg_ev("tool", 3) == MsgEvNone);
    CHECK(parse_msg_ev("", 0) == MsgEvNone);
    CHECK(parse_msg_ev("TOOL", 4) == MsgEvNone); /* exact spelling */
    apply(&m, "sid=s\nev=tool\nquiet=1\n");
    CHECK(m.last_ev == MsgEvTool && m.last_quiet && m.last_ignored == 0);
    apply(&m, "sid=s\nev=nonsense\n");
    CHECK(m.last_ev == MsgEvNone && m.last_ignored == 0); /* a known key with an odd value */
    apply(&m, "sid=s\n");
    CHECK(m.last_ev == MsgEvNone);
    apply(&m, "sid=s\nev=task\nev=session\n");
    CHECK(m.last_ev == MsgEvSession); /* last wins */
    apply(&m, "sid=s\nop=remove\nev=tool\n");
    CHECK(m.last_ev == MsgEvTool && m.last_removed);
}

static void test_turn_tokens(void) {
    BridgeModel m;
    reset(&m);
    apply(&m, "sid=s\ntok=5.7k\n");
    Session* s = last(&m);
    CHECK_STR(s->tok, "5.7k");
    CHECK(m.last_tab_keys == TAB_KEY_TOK && m.last_tab_bad == 0);
    char out[TAB_DESC_LEN];
    describe_tab_keys(&m, out, sizeof(out));
    CHECK_STR(out, " tok=5.7k");
    apply(&m, "sid=s\ntok=\n");
    CHECK(m.last_tab_bad == TAB_KEY_TOK); /* empty: kept */
    CHECK_STR(s->tok, "5.7k");
    apply(&m, "sid=s\ntitle=t\n");
    CHECK_STR(s->tok, "5.7k"); /* sticky */
    apply(&m, "sid=s\ntok=123456789\n");
    CHECK_STR(s->tok, "12345678"); /* cut to TOK_LEN */
    apply(&m, "sid=other\n");
    CHECK(last(&m)->tok[0] == 0);
}

static void test_browse_pages(void) {
    BridgeModel m;
    reset(&m);
    apply(&m, "sid=s\ntitle=t\n"); /* a session, untouched by the pages below */
    apply(&m, "op=list\nsid=s\npath=src\nitems=lib/|a.py|b.txt||x\x01y\nmore=1\n");
    CHECK(m.last_browse && m.last_sess == -1 && session_count(&m) == 1);
    const Browse* b = &m.browse;
    CHECK(b->active && !b->is_file && b->more && b->n == 4);
    CHECK_STR(b->sid, "s");
    CHECK_STR(b->path, "src");
    CHECK_STR(b->items[0], "lib/");
    CHECK_STR(b->items[1], "a.py");
    CHECK_STR(b->items[3], "x?y");
    apply(&m, "op=file\nsid=s\npath=src/a.py\ntext=line1\\nline2\n");
    CHECK(m.last_browse && b->active && b->is_file && b->n == 0 && !b->more);
    CHECK_STR(b->text, "line1\nline2");
    CHECK_STR(b->path, "src/a.py");
    /* bounds: many long entries */
    static char big[2048];
    size_t used = (size_t)snprintf(big, sizeof(big), "op=list\nsid=s\nitems=");
    for(int i = 0; i < 40 && used + 70 < sizeof(big); i++) {
        for(int k = 0; k < 60; k++)
            big[used++] = (char)('a' + (i + k) % 26);
        big[used++] = '|';
    }
    big[used++] = '\n';
    apply_message(&m, big, used);
    CHECK(b->n == BROWSE_MAX && !b->is_file);
    for(unsigned i = 0; i < BROWSE_MAX; i++)
        CHECK(strlen(b->items[i]) == BROWSE_NAME_LEN);
    /* a normal message leaves the page alone and is not a page */
    apply(&m, "sid=s\ntitle=again\n");
    CHECK(!m.last_browse && m.last_sess >= 0 && b->active && b->n == BROWSE_MAX);
}

static bool launch_list_ok(const LaunchList* l) {
    if(l->n > LAUNCH_MAX) return false;
    for(unsigned i = 0; i < LAUNCH_MAX; i++) {
        size_t n = strlen(l->names[i]);
        if(n > LAUNCH_NAME_LEN || strlen(l->next[i]) > LAUNCH_NEXT_LEN) return false;
        if(strlen(l->desc[i]) > LAUNCH_DESC_LEN || !printable(l->desc[i], false)) return false;
        if(!printable(l->names[i], false) || !printable(l->next[i], false)) return false;
        /* names fill [0, n) and are never empty; the rest is empty and not running */
        if(i < l->n ? n == 0 : (n != 0 || l->next[i][0] != 0 || l->run[i] || l->desc[i][0] != 0))
            return false;
    }
    return true;
}

static void test_launch_list(void) {
    BridgeModel m;
    reset(&m);
    apply(&m, "sid=s\ntitle=t\n"); /* a session, untouched by the answers below */
    uint32_t seq = m.seq;
    apply(
        &m, "op=launchlist\nitems=nightly|review pr|fix-ci\nnext=09:00|Mon 09:00|-\nrun=0|1|0\n");
    CHECK(m.last_launch == LaunchMsgList && !m.last_browse && m.last_sess == -1);
    CHECK(session_count(&m) == 1 && m.seq == seq && !m.browse.active);
    const LaunchList* l = &m.launches;
    CHECK(l->n == 3 && launch_list_ok(l));
    CHECK_STR(l->names[0], "nightly");
    CHECK_STR(l->names[1], "review pr");
    CHECK_STR(l->names[2], "fix-ci");
    CHECK_STR(l->next[0], "09:00");
    CHECK_STR(l->next[1], "Mon 09:00");
    CHECK_STR(l->next[2], "-");
    CHECK(!l->run[0] && l->run[1] && !l->run[2]);
    /* no desc key (an older computer side): every description is empty */
    CHECK(l->desc[0][0] == 0 && l->desc[1][0] == 0 && l->desc[2][0] == 0);

    /* desc is the fourth list: one description per name, empty for a template without one */
    apply(
        &m,
        "op=launchlist\nitems=nightly|review pr|fix-ci\nnext=09:00|Mon 09:00|-\nrun=0|1|0\n"
        "desc=Build and test main||Fix the failing CI job\n");
    CHECK(m.last_launch == LaunchMsgList && l->n == 3 && launch_list_ok(l));
    CHECK_STR(l->names[1], "review pr");
    CHECK_STR(l->desc[0], "Build and test main");
    CHECK_STR(l->desc[1], "");
    CHECK_STR(l->desc[2], "Fix the failing CI job");
    /* the next list without desc clears them; a short desc leaves "", a long one is ignored */
    apply(&m, "op=launchlist\nitems=nightly|review pr\n");
    CHECK(l->n == 2 && launch_list_ok(l) && l->desc[0][0] == 0 && l->desc[1][0] == 0);
    apply(&m, "op=launchlist\nitems=a|b|c\ndesc=first\n");
    CHECK(l->n == 3 && launch_list_ok(l) && l->desc[1][0] == 0 && l->desc[2][0] == 0);
    CHECK_STR(l->desc[0], "first");
    apply(&m, "op=launchlist\nitems=a|b|c\ndesc=d0|d1|d2|d3\n");
    CHECK(l->n == 3 && launch_list_ok(l));
    CHECK_STR(l->desc[2], "d2");

    /* a normal message is not an answer and leaves the list alone */
    apply(&m, "sid=s\ntitle=again\n");
    CHECK(m.last_launch == LaunchMsgNone && m.last_sess >= 0 && l->n == 3);

    /* no templates: an empty items, or none at all; the old list is gone */
    apply(&m, "op=launchlist\nitems=\nnext=\nrun=\n");
    CHECK(m.last_launch == LaunchMsgList && l->n == 0 && launch_list_ok(l));
    apply(&m, "op=launchlist\nitems=a\n");
    CHECK(l->n == 1);
    apply(&m, "op=launchlist\n");
    CHECK(l->n == 0 && launch_list_ok(l));
    apply(&m, "op=launchlist"); /* no newline at all */
    CHECK(m.last_launch == LaunchMsgList && l->n == 0);

    /* any key order, the op last, no final newline, the last line of a key wins */
    apply(&m, "run=1|1\nitems=old\nnext=in 5m|in 9m\nitems=a|b\nop=launchlist");
    CHECK(l->n == 2 && l->run[0] && l->run[1]);
    CHECK_STR(l->names[0], "a");
    CHECK_STR(l->next[1], "in 9m");

    /* counts that do not match: short next / run give "" / not running, long ones are ignored */
    apply(&m, "op=launchlist\nitems=a|b|c\nnext=09:00\nrun=1|1|1|1|1\n");
    CHECK(l->n == 3 && launch_list_ok(l));
    CHECK_STR(l->next[0], "09:00");
    CHECK_STR(l->next[1], "");
    CHECK_STR(l->next[2], "");
    CHECK(l->run[0] && l->run[1] && l->run[2]);
    apply(&m, "op=launchlist\nitems=a|b\nnext=1|2|3|4\nrun=\n");
    CHECK(l->n == 2 && !l->run[0] && !l->run[1]);
    CHECK_STR(l->next[1], "2");

    /* an empty name is dropped together with its next, run and desc: the others keep theirs */
    apply(
        &m,
        "op=launchlist\nitems=|a||b|\nnext=n0|n1|n2|n3|n4\nrun=1|0|1|1|1\ndesc=d0|d1|d2|d3|d4\n");
    CHECK(l->n == 2 && launch_list_ok(l));
    CHECK_STR(l->names[0], "a");
    CHECK_STR(l->next[0], "n1");
    CHECK_STR(l->desc[0], "d1");
    CHECK(!l->run[0]);
    CHECK_STR(l->names[1], "b");
    CHECK_STR(l->next[1], "n3");
    CHECK_STR(l->desc[1], "d3");
    CHECK(l->run[1]);

    /* run is true for exactly "1" */
    apply(&m, "op=launchlist\nitems=a|b|c|d|e\nrun=1|11|yes| 1|01\n");
    CHECK(l->n == 5 && l->run[0] && !l->run[1] && !l->run[2] && !l->run[3] && !l->run[4]);

    /* limits: 8 templates, 24, 10 and 40 characters, non-printable bytes become '?' */
    static char big[2000];
    size_t used = (size_t)snprintf(big, sizeof(big), "op=launchlist\nitems=");
    for(int i = 0; i < 12; i++) {
        for(int k = 0; k < 40; k++)
            big[used++] = (char)('a' + i);
        big[used++] = '|';
    }
    used += (size_t)snprintf(big + used, sizeof(big) - used, "\nnext=");
    for(int i = 0; i < 12; i++) {
        for(int k = 0; k < 30; k++)
            big[used++] = (char)('0' + i % 10);
        big[used++] = '|';
    }
    used += (size_t)snprintf(big + used, sizeof(big) - used, "\ndesc=");
    for(int i = 0; i < 12; i++) {
        for(int k = 0; k < 60; k++)
            big[used++] = (char)('A' + i);
        big[used++] = '|';
    }
    used += (size_t)snprintf(big + used, sizeof(big) - used, "\nrun=1|1|1|1|1|1|1|1|1|1|1|1\n");
    apply_message(&m, big, used);
    CHECK(l->n == LAUNCH_MAX && launch_list_ok(l));
    for(unsigned i = 0; i < LAUNCH_MAX; i++) {
        CHECK(all_char(l->names[i], (char)('a' + (int)i), LAUNCH_NAME_LEN));
        CHECK(all_char(l->next[i], (char)('0' + (int)i), LAUNCH_NEXT_LEN));
        CHECK(all_char(l->desc[i], (char)('A' + (int)i), LAUNCH_DESC_LEN));
        CHECK(l->run[i]);
    }
    static const char odd[] = "op=launchlist\nitems=a\x01"
                              "b|\xff\xfe|c\0d\nnext=1\t2|\x7f\ndesc=x\ty|\x80\n";
    apply_message(&m, odd, sizeof(odd) - 1);
    CHECK(l->n == 3 && launch_list_ok(l));
    CHECK_STR(l->names[0], "a?b");
    CHECK_STR(l->names[1], "??");
    CHECK_STR(l->names[2], "c?d");
    CHECK_STR(l->next[0], "1?2");
    CHECK_STR(l->next[1], "?");
    CHECK_STR(l->desc[0], "x?y");
    CHECK_STR(l->desc[1], "?");
    CHECK_STR(l->desc[2], "");

    /* the parser by itself: NULL and empty input give an empty list */
    LaunchList out;
    memset(&out, 0x5A, sizeof(out));
    parse_launch_list(NULL, 0, &out);
    CHECK(out.n == 0 && launch_list_ok(&out));
    memset(&out, 0x5A, sizeof(out));
    parse_launch_list("", 0, &out);
    CHECK(out.n == 0 && launch_list_ok(&out));
    memset(&out, 0x5A, sizeof(out));
    parse_launch_list("items=x|y", 7, &out); /* size, not the terminator, ends the text */
    CHECK(out.n == 1 && launch_list_ok(&out));
    CHECK_STR(out.names[0], "x");
    parse_launch_list("items=x", 7, NULL); /* no crash */
}

static void test_launch_result(void) {
    BridgeModel m;
    reset(&m);
    apply(&m, "sid=s\ntitle=t\n");
    apply(&m, "op=launchlist\nitems=nightly\n");
    apply(&m, "op=launched\nname=nightly\nok=1\nnote=Started\n");
    CHECK(m.last_launch == LaunchMsgResult && m.last_sess == -1 && session_count(&m) == 1);
    CHECK(m.launches.n == 1); /* the list stays */
    const LaunchResult* r = &m.launched;
    CHECK(r->ok);
    CHECK_STR(r->name, "nightly");
    CHECK_STR(r->note, "Started");

    apply(&m, "note=tmux is not installed\nok=0\nname=fix-ci\nop=launched");
    CHECK(m.last_launch == LaunchMsgResult && !r->ok);
    CHECK_STR(r->name, "fix-ci");
    CHECK_STR(r->note, "tmux is not installed");

    /* ok only for exactly "1"; missing keys read as empty and not ok */
    static const char* const not_ok[] = {"0", "", "2", "11", "yes", " 1", "1 ", "true"};
    for(size_t i = 0; i < sizeof(not_ok) / sizeof(not_ok[0]); i++) {
        char msg[64];
        snprintf(msg, sizeof(msg), "op=launched\nname=a\nok=%s\n", not_ok[i]);
        apply(&m, msg);
        CHECK(!r->ok);
    }
    apply(&m, "op=launched\n");
    CHECK(m.last_launch == LaunchMsgResult && !r->ok && r->name[0] == 0 && r->note[0] == 0);
    apply(&m, "op=launched\nok=1\n");
    CHECK(r->ok && r->name[0] == 0 && r->note[0] == 0);

    /* limits and non-printable bytes; a '=' or '|' in the note is kept */
    static char big[400];
    size_t used = (size_t)snprintf(big, sizeof(big), "op=launched\nok=1\nname=");
    for(int k = 0; k < 100; k++)
        big[used++] = 'n';
    used += (size_t)snprintf(big + used, sizeof(big) - used, "\nnote=");
    for(int k = 0; k < 200; k++)
        big[used++] = 'x';
    apply_message(&m, big, used);
    CHECK(
        r->ok && all_char(r->name, 'n', LAUNCH_NAME_LEN) &&
        all_char(r->note, 'x', LAUNCH_NOTE_LEN));
    static const char odd[] = "op=launched\nname=a\tb\nnote=exit=2|\x80\0z\nok=1";
    apply_message(&m, odd, sizeof(odd) - 1);
    CHECK(r->ok);
    CHECK_STR(r->name, "a?b");
    CHECK_STR(r->note, "exit=2|??z");

    LaunchResult out;
    memset(&out, 0x5A, sizeof(out));
    parse_launch_result(NULL, 0, &out);
    CHECK(!out.ok && out.name[0] == 0 && out.note[0] == 0);
    parse_launch_result("ok=1", 4, NULL); /* no crash */

    /* the session ops still work as before around these */
    apply(&m, "op=remove\nsid=s\n");
    CHECK(m.last_launch == LaunchMsgNone && m.last_removed && session_count(&m) == 0);
}

static void test_format_age(void) {
    char out[16];
    static const struct {
        uint32_t s;
        const char* text;
    } cases[] = {
        {0, "0s"},
        {59, "59s"},
        {60, "1m"},
        {119, "1m"},
        {3599, "59m"},
        {3600, "1h 00m"},
        {3660, "1h 01m"},
        {86399, "23h 59m"},
        {86400, "1d 0h"},
        {90000, "1d 1h"},
        {4294967295u, "49710d 6h"},
    };
    for(size_t i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
        size_t n = format_age(cases[i].s, out, sizeof(out));
        CHECK(n == strlen(cases[i].text));
        CHECK_STR(out, cases[i].text);
    }
    for(size_t cap = 1; cap <= sizeof(out); cap++) { /* cut, never past the cap */
        memset(out, 'z', sizeof(out));
        size_t n = format_age(86399, out, cap);
        CHECK(n < cap && strlen(out) == n);
    }
    out[0] = 'z';
    CHECK(format_age(5, out, 0) == 0 && out[0] == 'z');
    CHECK(format_age(5, NULL, 8) == 0);
}

static void test_reset_and_cwd(void) {
    BridgeModel m;
    reset(&m);
    apply(&m, "sid=s\nreset5h=2h13m\nreset7d=3d4h\ncwd=/home/user/project\n");
    Session* s = last(&m);
    CHECK_STR(s->reset5h, "2h13m");
    CHECK_STR(s->reset7d, "3d4h");
    CHECK_STR(s->cwd, "/home/user/project");
    char out[TAB_DESC_LEN];
    describe_tab_keys(&m, out, sizeof(out));
    CHECK_STR(out, " reset5h=2h13m reset7d=3d4h cwd=18");
    apply(&m, "sid=s\nreset5h=\ncwd=\n");
    CHECK_STR(s->reset5h, "2h13m"); /* empty keeps the old value */
    CHECK_STR(s->cwd, "/home/user/project");
    CHECK(m.last_tab_bad == (TAB_KEY_RESET5H | TAB_KEY_CWD));
    apply(&m, "sid=s\nreset5h=123456789abc\n");
    CHECK_STR(s->reset5h, "12345678"); /* cut to RESET_LEN */
    apply(&m, "sid=other\n");
    CHECK(last(&m)->reset5h[0] == 0 && last(&m)->cwd[0] == 0);
}

static void test_plan_and_cost(void) {
    BridgeModel m;
    reset(&m);
    apply(&m, "sid=s\nplan5h=42\nplan7d=17\ncost=$1.23\n");
    Session* s = last(&m);
    CHECK(s->plan5h == 42 && s->plan7d == 17);
    CHECK_STR(s->cost, "$1.23");
    CHECK(
        m.last_tab_keys == (TAB_KEY_PLAN5H | TAB_KEY_PLAN7D | TAB_KEY_COST) &&
        m.last_tab_bad == 0);
    char out[TAB_DESC_LEN];
    describe_tab_keys(&m, out, sizeof(out));
    CHECK_STR(out, " plan5h=42 plan7d=17 cost=$1.23");

    /* sticky: a message without them keeps them; bad values are dropped and keep the old ones */
    apply(&m, "sid=s\ntitle=t\n");
    CHECK(s->plan5h == 42 && s->plan7d == 17);
    CHECK_STR(s->cost, "$1.23");
    apply(&m, "sid=s\nplan5h=101\nplan7d=-1\ncost=\n");
    CHECK(s->plan5h == 42 && s->plan7d == 17);
    CHECK_STR(s->cost, "$1.23");
    CHECK(m.last_tab_bad == (TAB_KEY_PLAN5H | TAB_KEY_PLAN7D | TAB_KEY_COST));
    describe_tab_keys(&m, out, sizeof(out));
    CHECK_STR(out, " plan5h=? plan7d=? cost=?");
    /* edges, cut and sanitised cost */
    apply(&m, "sid=s\nplan5h=0\nplan7d=100\ncost=$123456789.123456\n");
    CHECK(s->plan5h == 0 && s->plan7d == 100);
    CHECK_STR(s->cost, "$123456789.1");
    apply(
        &m,
        "sid=s\ncost=a\x01"
        "b\xff"
        "c\n");
    CHECK_STR(s->cost, "a?b?c");
    /* a new session starts without them */
    apply(&m, "sid=other\n");
    Session* o = last(&m);
    CHECK(o->plan5h == TAB_NONE && o->plan7d == TAB_NONE && o->cost[0] == 0);
}

static void test_describe_tab_keys(void) {
    BridgeModel m;
    char out[TAB_DESC_LEN];
    reset(&m);

    apply(&m, "sid=s\ntitle=t\n");
    CHECK(describe_tab_keys(&m, out, sizeof(out)) == 0);
    CHECK_STR(out, "");

    apply(&m, "sid=s\nctx_pct=48\nturns=12\nsubn=2\nsubs=a|b\nmodel=opus 4.1\n");
    size_t n = describe_tab_keys(&m, out, sizeof(out));
    CHECK_STR(out, " ctx=48 turns=12 subn=2 subs=2 model=opus 4.1");
    CHECK(n == strlen(out));

    /* dropped values print "?"; only the keys the message carried appear */
    apply(&m, "sid=s\nctx_pct=101\nmodel=\n");
    describe_tab_keys(&m, out, sizeof(out));
    CHECK_STR(out, " ctx=? model=?");
    apply(&m, "sid=s\nturns=x\nsubn=-1\nsubs=\n");
    describe_tab_keys(&m, out, sizeof(out));
    CHECK_STR(out, " turns=? subn=? subs=0");

    /* the longest line fits TAB_DESC_LEN */
    static char big[512];
    size_t used = (size_t)snprintf(
        big,
        sizeof(big),
        "sid=s\nctx_pct=100\nturns=9999\nsubn=99\nsubs=a|b|c|d\nsubdone=x|y|z|w\nplan5h=100\nplan7d=100\n"
        "cost=CCCCCCCCCCCCCCCC\nmodel=MMMMMMMMMMMMMMMM\n");
    apply_message(&m, big, used);
    n = describe_tab_keys(&m, out, sizeof(out));
    CHECK_STR(
        out,
        " ctx=100 turns=9999 subn=99 subs=4 subdone=3 plan5h=100 plan7d=100 cost=CCCCCCCCCCCC model=MMMMMMMMMMMM");
    CHECK(n == 103 && n + 1 < sizeof(out));

    /* small buffers are cut and stay terminated */
    char tiny[8];
    n = describe_tab_keys(&m, tiny, sizeof(tiny));
    CHECK(n == 7);
    CHECK_STR(tiny, " ctx=10");
    char one[1];
    CHECK(describe_tab_keys(&m, one, 1) == 0 && one[0] == 0);
    CHECK(describe_tab_keys(&m, NULL, 10) == 0);
    CHECK(describe_tab_keys(&m, out, 0) == 0);
}

/* ---------- hardware messages: op=ir, op=irdone, op=tagged, badge, op=irkey, op=tag ---- */

static IrDrop ir(const char* msg, IrCmd* out) {
    return parse_ir(msg, strlen(msg), out);
}

static void test_parse_ir(void) {
    IrCmd c;
    memset(&c, 0x5A, sizeof(c));
    CHECK(ir("op=ir\nproto=NEC\naddr=04\ncmd=08\nn=2\n", &c) == IrDropNone);
    CHECK(c.drop == IrDropNone && c.addr == 0x04 && c.cmd == 0x08 && c.n == 2);
    CHECK_STR(c.proto, "NEC");
    /* any order, no trailing newline, either hex case, 8 digits, the name's case kept */
    CHECK(ir("n=3\ncmd=ffFFffFF\naddr=0\nproto=Samsung32\nop=ir", &c) == IrDropNone);
    CHECK(c.addr == 0 && c.cmd == 0xFFFFFFFFu && c.n == 3);
    CHECK_STR(c.proto, "Samsung32");
    /* n missing: once */
    CHECK(ir("op=ir\nproto=RC5\naddr=1F\ncmd=3f\n", &c) == IrDropNone && c.n == 1);
    /* the last line for a key wins; unknown keys are skipped */
    CHECK(ir("proto=NEC\nproto=RC6\naddr=1\naddr=2\ncmd=3\ncmd=4\nn=1\nn=2\nx=y\n", &c) == 0);
    CHECK(c.addr == 2 && c.cmd == 4 && c.n == 2);
    CHECK_STR(c.proto, "RC6");
    /* a name of exactly the limit, with the two marks allowed */
    CHECK(ir("proto=Abcdefgh_1234-xy\naddr=1\ncmd=1\n", &c) == IrDropNone);
    CHECK_STR(c.proto, "Abcdefgh_1234-xy");
    CHECK(strlen(c.proto) == IR_PROTO_LEN);

    /* every way to be wrong drops the signal and leaves nothing to send */
    static const struct {
        const char* msg;
        IrDrop drop;
    } bad[] = {
        {"", IrDropNoProto},
        {"op=ir\n", IrDropNoProto},
        {"op=ir\naddr=1\ncmd=1\n", IrDropNoProto},
        {"proto=\naddr=1\ncmd=1\n", IrDropNoProto},
        {"proto=Abcdefgh_1234-xyz\naddr=1\ncmd=1\n", IrDropBadProto}, /* 17 characters */
        {"proto=NEC ext\naddr=1\ncmd=1\n", IrDropBadProto},
        {"proto= NEC\naddr=1\ncmd=1\n", IrDropBadProto},
        {"proto=NEC\r\naddr=1\ncmd=1\n", IrDropBadProto},
        {"proto=N|C\naddr=1\ncmd=1\n", IrDropBadProto},
        {"proto=N\x80\naddr=1\ncmd=1\n", IrDropBadProto},
        {"proto=NEC\ncmd=1\n", IrDropBadAddr},
        {"proto=NEC\naddr=\ncmd=1\n", IrDropBadAddr},
        {"proto=NEC\naddr=123456789\ncmd=1\n", IrDropBadAddr}, /* 9 digits */
        {"proto=NEC\naddr=0x04\ncmd=1\n", IrDropBadAddr},
        {"proto=NEC\naddr=04 00\ncmd=1\n", IrDropBadAddr},
        {"proto=NEC\naddr=-1\ncmd=1\n", IrDropBadAddr},
        {"proto=NEC\naddr=1g\ncmd=1\n", IrDropBadAddr},
        {"proto=NEC\naddr=1\n", IrDropBadCmd},
        {"proto=NEC\naddr=1\ncmd=\n", IrDropBadCmd},
        {"proto=NEC\naddr=1\ncmd=1 \n", IrDropBadCmd},
        {"proto=NEC\naddr=1\ncmd=100000000\n", IrDropBadCmd},
        {"proto=NEC\naddr=1\ncmd=1\nn=0\n", IrDropBadN},
        {"proto=NEC\naddr=1\ncmd=1\nn=4\n", IrDropBadN},
        {"proto=NEC\naddr=1\ncmd=1\nn=\n", IrDropBadN},
        {"proto=NEC\naddr=1\ncmd=1\nn=-1\n", IrDropBadN},
        {"proto=NEC\naddr=1\ncmd=1\nn=2x\n", IrDropBadN},
        {"proto=NEC\naddr=1\ncmd=1\nn=99999999999\n", IrDropBadN},
        {"proto=NEC\naddr=1\ncmd=1\nn=2\nn=\n", IrDropBadN}, /* the last n counts */
    };
    for(size_t i = 0; i < sizeof(bad) / sizeof(bad[0]); i++) {
        memset(&c, 0x5A, sizeof(c));
        IrDrop d = ir(bad[i].msg, &c);
        if(d != bad[i].drop) fprintf(stderr, "case %zu: got %s\n", i, ir_drop_name(d));
        CHECK(d == bad[i].drop);
        CHECK(c.drop == bad[i].drop && c.n == 0 && c.addr == 0 && c.cmd == 0 && c.proto[0] == 0);
    }
    /* a NUL inside the name */
    static const char nul[] = "proto=N\0C\naddr=1\ncmd=1\n";
    CHECK(parse_ir(nul, sizeof(nul) - 1, &c) == IrDropBadProto);
    CHECK(parse_ir(NULL, 0, &c) == IrDropNoProto);
    CHECK(parse_ir("proto=NEC\naddr=1\ncmd=1\n", 23, NULL) == IrDropNone); /* no crash */

    CHECK_STR(ir_drop_name(IrDropNone), "ok");
    CHECK_STR(ir_drop_name(IrDropNoProto), "no-proto");
    CHECK_STR(ir_drop_name(IrDropBadProto), "bad-proto");
    CHECK_STR(ir_drop_name(IrDropBadAddr), "bad-addr");
    CHECK_STR(ir_drop_name(IrDropBadCmd), "bad-cmd");
    CHECK_STR(ir_drop_name(IrDropBadN), "bad-n");
    CHECK_STR(ir_drop_name(IrDropCount), "?");
    CHECK_STR(ir_drop_name((IrDrop)-1), "?");
}

static void test_hw_ops(void) {
    BridgeModel m;
    reset(&m);
    apply(&m, "sid=s\ntitle=t\nstate=running\n");
    CHECK(m.last_hw == HwMsgNone);
    Session before = m.sessions[0];
    uint32_t seq = m.seq;

    /* op=ir touches no session, valid or not */
    apply(&m, "op=ir\nproto=NEC\naddr=4\ncmd=8\nn=1\n");
    CHECK(m.last_hw == HwMsgIr && m.last_sess == -1 && !m.last_removed && m.seq == seq);
    CHECK(m.last_launch == LaunchMsgNone && !m.last_browse && session_count(&m) == 1);
    CHECK(m.ir.drop == IrDropNone && m.ir.addr == 4 && m.ir.cmd == 8 && m.ir.n == 1);
    CHECK(memcmp(&before, &m.sessions[0], sizeof(before)) == 0);
    apply(&m, "op=ir\nproto=NEC\naddr=zz\ncmd=8\n");
    CHECK(m.last_hw == HwMsgIr && m.ir.drop == IrDropBadAddr && m.ir.proto[0] == 0);
    apply(&m, "proto=NEC\naddr=4\ncmd=8\nop=ir"); /* op last, no newline */
    CHECK(m.last_hw == HwMsgIr && m.ir.drop == IrDropNone);

    /* op=irdone and op=tagged: ok only for exactly "1", the note cut and made printable */
    apply(&m, "op=irdone\nok=1\nnote=Approved\n");
    CHECK(m.last_hw == HwMsgIrDone && m.last_sess == -1 && m.irdone.ok);
    CHECK_STR(m.irdone.note, "Approved");
    apply(&m, "op=tagged\nok=0\nnote=Unknown tag\n");
    CHECK(m.last_hw == HwMsgTagged && m.last_sess == -1 && !m.tagged.ok);
    CHECK_STR(m.tagged.note, "Unknown tag");
    CHECK(m.irdone.ok); /* each keeps its own result */
    CHECK_STR(m.irdone.note, "Approved");
    apply(&m, "op=tagged\n");
    CHECK(m.last_hw == HwMsgTagged && !m.tagged.ok && m.tagged.note[0] == 0);
    static const char* const not_ok[] = {"0", "", "2", "11", "yes", " 1", "1 ", "true"};
    for(size_t i = 0; i < sizeof(not_ok) / sizeof(not_ok[0]); i++) {
        char msg[64];
        snprintf(msg, sizeof(msg), "op=tagged\nok=%s\nnote=n\n", not_ok[i]);
        apply(&m, msg);
        CHECK(!m.tagged.ok);
    }
    static char big[200];
    size_t used = (size_t)snprintf(big, sizeof(big), "op=irdone\nok=1\nnote=");
    for(int k = 0; k < 120; k++)
        big[used++] = 'x';
    apply_message(&m, big, used);
    CHECK(m.irdone.ok && all_char(m.irdone.note, 'x', HW_NOTE_LEN));
    static const char odd[] = "op=tagged\nnote=a\tb=|\x80\0z\nok=1";
    apply_message(&m, odd, sizeof(odd) - 1);
    CHECK(m.tagged.ok);
    CHECK_STR(m.tagged.note, "a?b=|??z");
    HwNote out;
    memset(&out, 0x5A, sizeof(out));
    parse_hw_note(NULL, 0, &out);
    CHECK(!out.ok && out.note[0] == 0);
    parse_hw_note("ok=1", 4, NULL); /* no crash */

    /* nothing above moved the session, and the session ops still work */
    CHECK(memcmp(&before, &m.sessions[0], sizeof(before)) == 0 && m.seq == seq);
    apply(&m, "sid=s\ntitle=u\n");
    CHECK(m.last_hw == HwMsgNone && m.last_sess == 0);
    /* an op this app does not know is still a plain update, as before */
    apply(&m, "op=irx\nsid=s\ntitle=v\n");
    CHECK(m.last_hw == HwMsgNone && m.last_sess == 0);
}

static void test_badge(void) {
    BridgeModel m;
    reset(&m);
    apply(&m, "sid=s\nstate=ask\nid=q1\ntitle=Bash\nbody=rm -rf build\nopts=Tap badge\nbadge=1\n");
    CHECK(m.ask.active && m.ask.badge && m.ask.n_opts == 1 && m.last_ignored == 0);
    CHECK_STR(m.ask.opts[0], "Tap badge");
    /* Back is the normal dismissed reply */
    char out[128];
    int n = format_reply(&m, -1, out, sizeof(out));
    CHECK(n > 0);
    CHECK_STR(out, "id=q1\nsid=s\nindex=-1\nlabel=\n");
    apply_reply(&m, -1);
    CHECK(!m.ask.active);

    /* the next question is a plain one unless it says badge=1 again */
    apply(&m, "sid=s\nstate=ask\nid=q2\nopts=Yes|No\n");
    CHECK(m.ask.active && !m.ask.badge);
    /* only exactly "1"; the last line wins; before or after opts */
    static const char* const not_badge[] = {"0", "", "2", "11", "yes", " 1", "true"};
    for(size_t i = 0; i < sizeof(not_badge) / sizeof(not_badge[0]); i++) {
        char msg[96];
        snprintf(msg, sizeof(msg), "sid=s\nbadge=%s\nstate=ask\nopts=A\n", not_badge[i]);
        apply(&m, msg);
        CHECK(m.ask.active && !m.ask.badge);
    }
    apply(&m, "badge=1\nsid=s\nstate=ask\n");
    CHECK(m.ask.active && m.ask.badge && m.ask.n_opts == 1); /* no opts: the "OK" default */
    apply(&m, "sid=s\nstate=ask\nbadge=1\nbadge=0\n");
    CHECK(m.ask.active && !m.ask.badge);
    apply(&m, "sid=s\nstate=ask\nbadge=0\nbadge=1\n");
    CHECK(m.ask.badge);
    /* badge on a message that asks nothing opens no question */
    apply(&m, "sid=s\nstate=running\nbadge=1\n");
    CHECK(!m.ask.active);
    /* a second session's plain question replaces a badge one */
    apply(&m, "sid=s\nstate=ask\nbadge=1\n");
    apply(&m, "sid=t\nstate=ask\nopts=A|B\n");
    CHECK(m.ask.active && !m.ask.badge && m.ask.n_opts == 2);
}

static void test_format_hw(void) {
    char out[IRKEY_MSG_CAP];
    size_t n = format_irkey("NEC", 0x04, 0x08, out, sizeof(out));
    CHECK_STR(out, "op=irkey\nproto=NEC\naddr=4\ncmd=8\n");
    CHECK(n == strlen(out));
    n = format_irkey("Abcdefgh_1234-xy", 0xFFFFFFFFu, 0xABCDEF01u, out, sizeof(out));
    CHECK_STR(out, "op=irkey\nproto=Abcdefgh_1234-xy\naddr=FFFFFFFF\ncmd=ABCDEF01\n");
    CHECK(n == strlen(out) && n + 1 <= IRKEY_MSG_CAP); /* the longest message fits */
    /* what the app sends, the parser reads back the same */
    IrCmd c;
    CHECK(parse_ir(out, n, &c) == IrDropNone && c.addr == 0xFFFFFFFFu && c.cmd == 0xABCDEF01u);
    CHECK_STR(c.proto, "Abcdefgh_1234-xy");
    /* a name that could break the line format is never sent */
    memset(out, 'z', sizeof(out));
    CHECK(format_irkey("NEC\nop=launch", 1, 1, out, sizeof(out)) == 0 && out[0] == 0);
    CHECK(format_irkey("", 1, 1, out, sizeof(out)) == 0);
    CHECK(format_irkey(NULL, 1, 1, out, sizeof(out)) == 0);
    CHECK(format_irkey("Abcdefgh_1234-xyz", 1, 1, out, sizeof(out)) == 0);
    /* all or nothing on a small buffer */
    for(size_t cap = 1; cap < 33; cap++) {
        memset(out, 'z', sizeof(out));
        CHECK(format_irkey("NEC", 4, 8, out, cap) == 0 && out[0] == 0);
    }
    CHECK(format_irkey("NEC", 4, 8, out, 33) == 32);
    CHECK(format_irkey("NEC", 4, 8, NULL, 33) == 0);
    CHECK(format_irkey("NEC", 4, 8, out, 0) == 0);

    /* made-up UIDs: counting bytes */
    static const uint8_t uid[TAG_UID_MAX + 1] =
        {0x01, 0x23, 0x45, 0x67, 0x89, 0xAB, 0xCD, 0xEF, 0x00, 0xFF, 0x11};
    char tag[TAG_MSG_CAP];
    n = format_tag(uid, 4, "ISO14443-3A", tag, sizeof(tag));
    CHECK_STR(tag, "op=tag\nuid=01234567\nkind=ISO14443-3A\n");
    CHECK(n == strlen(tag));
    n = format_tag(uid, 7, "ISO14443-3A", tag, sizeof(tag));
    CHECK_STR(tag, "op=tag\nuid=0123456789ABCD\nkind=ISO14443-3A\n");
    n = format_tag(uid, 10, "0123456789abcdefXYZ", tag, sizeof(tag));
    CHECK_STR(tag, "op=tag\nuid=0123456789ABCDEF00FF\nkind=0123456789abcdef\n");
    CHECK(n == strlen(tag) && n + 1 <= TAG_MSG_CAP); /* the longest message fits */
    /* lengths outside 4..10 are never sent */
    static const size_t bad_len[] = {0, 1, 3, 11, 255, (size_t)-1};
    for(size_t i = 0; i < sizeof(bad_len) / sizeof(bad_len[0]); i++) {
        memset(tag, 'z', sizeof(tag));
        CHECK(format_tag(uid, bad_len[i], "x", tag, sizeof(tag)) == 0 && tag[0] == 0);
    }
    CHECK(format_tag(NULL, 4, "x", tag, sizeof(tag)) == 0);
    /* the kind: a default, and nothing that could start another line */
    format_tag(uid, 4, NULL, tag, sizeof(tag));
    CHECK_STR(tag, "op=tag\nuid=01234567\nkind=tag\n");
    format_tag(uid, 4, "", tag, sizeof(tag));
    CHECK_STR(tag, "op=tag\nuid=01234567\nkind=tag\n");
    format_tag(uid, 4, "a\nb\x80", tag, sizeof(tag));
    CHECK_STR(tag, "op=tag\nuid=01234567\nkind=a?b?\n");
    for(size_t cap = 1; cap < 30; cap++) {
        memset(tag, 'z', sizeof(tag));
        CHECK(format_tag(uid, 4, "tag", tag, cap) == 0 && tag[0] == 0);
    }
    CHECK(format_tag(uid, 4, "tag", tag, 30) == 29);
    CHECK(format_tag(uid, 4, "tag", NULL, 30) == 0);
    CHECK(format_tag(uid, 4, "tag", tag, 0) == 0);
}

/* Random and protocol-shaped bytes through the hardware parsers and formatters. */
static void test_fuzz_hw(void) {
    static const char alphabet[] =
        "op=ir\nop=irdone\nop=tagged\nproto=NEC\nproto=addr=cmd=n=1\nn=3\nok=1\nnote=badge=1\n"
        "0123456789abcdefABCDEFxg -_|\n\n==sid=a\nstate=ask\nopts=A|B\nop=remove\n";
    static unsigned char buf[300];
    BridgeModel m;
    reset(&m);
    srand(20261114u);
    for(int it = 0; it < 12000; it++) {
        size_t len = (size_t)(rand() % 301);
        for(size_t i = 0; i < len; i++) {
            buf[i] = (rand() % 10 == 0 || it < 2000) ?
                         (unsigned char)(rand() % 256) :
                         (unsigned char)alphabet[rand() % (sizeof(alphabet) - 1)];
        }
        if(rand() % 3 == 0) memcpy(buf, "op=ir\n", len < 6 ? len : 6);
        fuzz_round(&m, buf, len);
        CHECK(m.last_hw <= HwMsgTagged);
        CHECK(m.irdone.note[HW_NOTE_LEN] == 0 && printable(m.irdone.note, false));
        CHECK(m.tagged.note[HW_NOTE_LEN] == 0 && printable(m.tagged.note, false));

        IrCmd c;
        IrDrop d = parse_ir((const char*)buf, len, &c);
        CHECK((unsigned)d < IrDropCount && c.drop == d);
        if(m.last_hw == HwMsgIr) {
            CHECK(c.drop == m.ir.drop && c.n == m.ir.n && c.addr == m.ir.addr);
            CHECK(c.cmd == m.ir.cmd && !strcmp(c.proto, m.ir.proto));
        }
        if(d == IrDropNone) {
            /* a valid signal: in range, and it formats and parses back to itself */
            CHECK(c.n >= 1 && c.n <= IR_N_MAX);
            size_t pl = strlen(c.proto);
            CHECK(pl >= 1 && pl <= IR_PROTO_LEN && printable(c.proto, false));
            char out[IRKEY_MSG_CAP];
            size_t n = format_irkey(c.proto, c.addr, c.cmd, out, sizeof(out));
            CHECK(n > 0 && n < sizeof(out) && strlen(out) == n);
            IrCmd back;
            CHECK(parse_ir(out, n, &back) == IrDropNone);
            CHECK(back.addr == c.addr && back.cmd == c.cmd && !strcmp(back.proto, c.proto));
        } else {
            CHECK(c.n == 0 && c.proto[0] == 0 && c.addr == 0 && c.cmd == 0);
        }

        /* the formatters with random input and random room */
        char out[TAG_MSG_CAP + 8];
        size_t cap = (size_t)(rand() % (sizeof(out) + 1));
        size_t ulen = (size_t)(rand() % 14);
        char kind[24];
        size_t kl = (size_t)(rand() % sizeof(kind));
        for(size_t i = 0; i < kl; i++)
            kind[i] = (char)(rand() % 255 + 1);
        kind[kl] = 0;
        size_t n = format_tag(buf, ulen < len ? ulen : 0, kind, out, cap);
        CHECK(n < (cap ? cap : 1));
        if(cap) CHECK(strlen(out) == n && printable(out, true));
        if(n) CHECK(!strncmp(out, "op=tag\nuid=", 11) && out[n - 1] == '\n');
        n = format_irkey(kind, (uint32_t)rand(), (uint32_t)rand(), out, cap);
        CHECK(n < (cap ? cap : 1));
        if(cap) CHECK(strlen(out) == n && printable(out, true));
    }
}

/* ---------- 1.0 hardening ----------------------------------------------------------- */

/* The computer cuts a body to BODY_LEN characters, then escapes each line break as two bytes:
 * the app cuts after unescaping, so the whole text arrives. */
static void test_body_escaped_full(void) {
    static char msg[2 * BODY_LEN + 64];
    BridgeModel m;
    reset(&m);
    /* BODY_LEN line breaks: 2 * BODY_LEN bytes on the wire */
    size_t used = (size_t)snprintf(msg, sizeof(msg), "sid=s\nbody=");
    for(int i = 0; i < BODY_LEN; i++) {
        msg[used++] = '\\';
        msg[used++] = 'n';
    }
    msg[used++] = '\n';
    msg[used] = 0;
    apply(&m, msg);
    CHECK(all_char(last(&m)->body, '\n', BODY_LEN));
    /* exactly BODY_LEN characters, every other one a line break, ending on text */
    used = (size_t)snprintf(msg, sizeof(msg), "sid=s\nbody=");
    for(int i = 0; i < BODY_LEN; i++) {
        if(i % 2) {
            msg[used++] = '\\';
            msg[used++] = 'n';
        } else {
            msg[used++] = 'x';
        }
    }
    msg[used++] = 'Z'; /* one past the limit: cut */
    msg[used++] = '\n';
    msg[used] = 0;
    apply(&m, msg);
    const char* b = last(&m)->body;
    CHECK(strlen(b) == BODY_LEN);
    CHECK(b[0] == 'x' && b[1] == '\n' && b[BODY_LEN - 2] == 'x' && b[BODY_LEN - 1] == '\n');
    CHECK(strchr(b, 'Z') == NULL && strchr(b, '\\') == NULL);
    /* copy_unescaped on its own: cap 0, a lone backslash at the end, an embedded NUL */
    char out[8];
    copy_unescaped(out, 0, "abc", 3);
    CHECK_STR(out, "");
    copy_unescaped(out, 7, "ab\\", 3);
    CHECK_STR(out, "ab\\");
    copy_unescaped(out, 7, "a\\n\\nb", 6);
    CHECK_STR(out, "a\n\nb");
    copy_unescaped(out, 7, "a\0b", 3);
    CHECK_STR(out, "a");
    copy_unescaped(out, 2, "\\n\\n\\n", 6);
    CHECK_STR(out, "\n\n");
}

/* An empty option is not a button, and the reply still names the option's place in the list
 * the computer sent. */
static void test_empty_opts(void) {
    BridgeModel m;
    char out[128];
    reset(&m);
    apply(&m, "sid=s\nstate=ask\nid=q\nopts=a||b\n");
    CHECK(m.ask.n_opts == 2);
    CHECK_STR(m.ask.opts[0], "a");
    CHECK_STR(m.ask.opts[1], "b");
    format_reply(&m, 1, out, sizeof(out));
    CHECK_STR(out, "id=q\nsid=s\nindex=2\nlabel=b\n");
    format_reply(&m, 0, out, sizeof(out));
    CHECK_STR(out, "id=q\nsid=s\nindex=0\nlabel=a\n");
    format_reply(&m, -1, out, sizeof(out));
    CHECK_STR(out, "id=q\nsid=s\nindex=-1\nlabel=\n");

    apply(&m, "sid=s\nstate=ask\nid=q\nopts=|a\n");
    CHECK(m.ask.n_opts == 1);
    CHECK_STR(m.ask.opts[0], "a");
    format_reply(&m, 0, out, sizeof(out));
    CHECK_STR(out, "id=q\nsid=s\nindex=1\nlabel=a\n");

    apply(&m, "sid=s\nstate=ask\nid=q\nopts=a|\n");
    CHECK(m.ask.n_opts == 1);
    CHECK_STR(m.ask.opts[0], "a");

    apply(&m, "sid=s\nstate=ask\nid=q\nopts=||\n"); /* nothing left: the one OK button */
    CHECK(m.ask.n_opts == 1);
    CHECK_STR(m.ask.opts[0], "OK");
    format_reply(&m, 0, out, sizeof(out));
    CHECK_STR(out, "id=q\nsid=s\nindex=0\nlabel=OK\n");

    apply(&m, "sid=s\nstate=ask\nid=q\nopts=||||a|b|c|d|e\n"); /* at most MAX_OPTS shown */
    CHECK(m.ask.n_opts == MAX_OPTS);
    CHECK_STR(m.ask.opts[3], "d");
    format_reply(&m, 3, out, sizeof(out));
    CHECK_STR(out, "id=q\nsid=s\nindex=7\nlabel=d\n");
    for(int i = 0; i < m.ask.n_opts; i++)
        CHECK(m.ask.opts[i][0] != 0);
}

/* last_gone names the slot a message emptied: removed, or evicted for a new session. */
static void test_last_gone(void) {
    BridgeModel m;
    char msg[32];
    reset(&m);
    apply(&m, "sid=a\n");
    CHECK(m.last_gone == -1);
    apply(&m, "sid=b\n");
    apply(&m, "op=remove\nsid=a\n");
    CHECK(m.last_removed && m.last_gone == 0);
    apply(&m, "op=remove\nsid=zz\n"); /* nothing to remove */
    CHECK(!m.last_removed && m.last_gone == -1);
    apply(&m, "sid=b\ntitle=t\n");
    CHECK(m.last_gone == -1);
    apply(&m, "op=list\nsid=b\nitems=x\n"); /* a page touches no session */
    CHECK(m.last_gone == -1);
    reset(&m);
    for(int i = 0; i < MAX_SESSIONS; i++) {
        snprintf(msg, sizeof(msg), "sid=s%d\n", i);
        apply(&m, msg);
        CHECK(m.last_gone == -1);
    }
    apply(&m, "sid=new\n"); /* s0, the oldest, is evicted */
    CHECK(m.last_gone == 0 && m.last_sess == 0);
    apply(&m, "sid=new\nstate=done\n");
    CHECK(m.last_gone == -1);
}

static uint8_t chars_lines;
static char chars_out[8][WRAP_LINE_CAP];
static void chars_emit_test(void* ctx, uint8_t index, const char* line) {
    (void)ctx;
    CHECK(index == chars_lines && index < 8);
    CHECK(strlen(line) < WRAP_LINE_CAP);
    if(index < 8) snprintf(chars_out[index], WRAP_LINE_CAP, "%s", line);
    chars_lines++;
}

static uint16_t measure_5px(void* ctx, const char* s) {
    (void)ctx;
    return (uint16_t)(5 * strlen(s));
}

static uint16_t measure_wide(void* ctx, const char* s) {
    (void)ctx;
    return (uint16_t)(500 * strlen(s)); /* no character fits */
}

static void test_wrap_chars(void) {
    chars_lines = 0;
    CHECK(wrap_chars("abcdefgh", 20, 4, measure_5px, chars_emit_test, NULL) == 2);
    CHECK(chars_lines == 2);
    CHECK_STR(chars_out[0], "abcd");
    CHECK_STR(chars_out[1], "efgh");
    chars_lines = 0;
    CHECK(wrap_chars("abcdefghij", 20, 2, measure_5px, chars_emit_test, NULL) == 2);
    CHECK_STR(chars_out[1], "efgh"); /* cut at max_lines */
    chars_lines = 0;
    CHECK(wrap_chars("", 20, 4, measure_5px, chars_emit_test, NULL) == 0);
    CHECK(wrap_chars("abc", 20, 0, measure_5px, chars_emit_test, NULL) == 0);
    CHECK(chars_lines == 0);
    /* nothing fits: one character a line, never an empty line */
    CHECK(wrap_chars("xyz", 1, 8, measure_wide, chars_emit_test, NULL) == 3);
    CHECK_STR(chars_out[0], "x");
    CHECK_STR(chars_out[2], "z");
    /* everything fits: lines are cut by the buffer, not overrun */
    static char longs[300];
    memset(longs, 'p', sizeof(longs) - 1);
    longs[sizeof(longs) - 1] = 0;
    chars_lines = 0;
    uint8_t n = wrap_chars(longs, 65535, 8, measure_5px, chars_emit_test, NULL);
    CHECK(n == chars_lines && n >= 4);
    CHECK(strlen(chars_out[0]) == WRAP_LINE_CAP - 2);
}

static void test_scroll_and_window(void) {
    CHECK(scroll_max(0, 5) == 0 && scroll_max(5, 5) == 0 && scroll_max(9, 5) == 4);
    CHECK(scroll_max(255, 0) == 255);
    CHECK(scroll_move(0, 9, 5, -1) == 0);
    CHECK(scroll_move(0, 9, 5, 1) == 1);
    CHECK(scroll_move(4, 9, 5, 1) == 4);
    CHECK(scroll_move(200, 9, 5, 0) == 4); /* a stale scroll is pulled back */
    CHECK(scroll_move(200, 9, 5, -1) == 3);
    CHECK(scroll_move(3, 2, 5, 1) == 0); /* the text got shorter than the screen */

    uint8_t cur = 0, top = 0;
    CHECK(list_window(&cur, &top, 0, 4) == 0 && cur == 0); /* no rows */
    cur = 9;
    top = 0;
    CHECK(list_window(&cur, &top, 12, 4) == 6 && cur == 9);
    cur = 2;
    CHECK(list_window(&cur, &top, 12, 4) == 2);
    cur = 20; /* past the end (rows removed): back to the first */
    CHECK(list_window(&cur, &top, 12, 4) == 0 && cur == 0);
    cur = 2;
    top = 10;
    CHECK(list_window(&cur, &top, 3, 4) == 0); /* fewer rows than fit */
}

static void test_paths(void) {
    char out[CWD_LEN + 1];
    path_parent("a/b/c", out, sizeof(out));
    CHECK_STR(out, "a/b");
    path_parent("a", out, sizeof(out));
    CHECK_STR(out, "");
    path_parent("", out, sizeof(out));
    CHECK_STR(out, "");
    path_parent("/x", out, sizeof(out));
    CHECK_STR(out, "");
    path_parent(NULL, out, sizeof(out));
    CHECK_STR(out, "");
    char small[4];
    path_parent("abcdef/g", small, sizeof(small));
    CHECK_STR(small, "abc");

    CHECK(path_join("", "lib/", out, sizeof(out)) == 3);
    CHECK_STR(out, "lib");
    CHECK(path_join("src", "a.py", out, sizeof(out)) == 8);
    CHECK_STR(out, "src/a.py");
    path_join("src", "", out, sizeof(out));
    CHECK_STR(out, "src/");
    path_join(NULL, NULL, out, sizeof(out));
    CHECK_STR(out, "");
    /* a full path field: cut to what it holds, never past it */
    char dir[CWD_LEN + 1];
    memset(dir, 'd', CWD_LEN);
    dir[CWD_LEN] = 0;
    CHECK(path_join(dir, "name", out, sizeof(out)) == CWD_LEN);
    CHECK(all_char(out, 'd', CWD_LEN));
    dir[CWD_LEN - 2] = 0; /* room for the slash and one character */
    CHECK(path_join(dir, "name/", out, sizeof(out)) == CWD_LEN);
    CHECK(out[CWD_LEN - 2] == '/' && out[CWD_LEN - 1] == 'n');
    dir[CWD_LEN - 2] = 'd';
    dir[CWD_LEN - 1] = 0; /* no room for a slash: none is added */
    CHECK(path_join(dir, "n", out, sizeof(out)) == CWD_LEN);
    CHECK(out[CWD_LEN - 1] == 'n');
    path_join("a", "b", small, 1);
    CHECK_STR(small, "");
    CHECK(path_join("a", "b", NULL, 4) == 0);
    CHECK(path_join("a", "b", small, 0) == 0);
}

static void set_items(Browse* b, const char* const* items, uint8_t n) {
    memset(b, 0, sizeof(*b));
    b->active = true;
    b->n = n;
    for(uint8_t i = 0; i < n; i++)
        snprintf(b->items[i], sizeof(b->items[i]), "%s", items[i]);
}

/* The Diff tab's cursor skips headings and always ends; the old loop spun forever on two
 * headings in a row when moving up. */
static void test_browse_pick(void) {
    Browse b;
    static const char* const heads[] = {"#Staged", "#Changes"};
    set_items(&b, heads, 2);
    CHECK(browse_pick(&b, 1, -1) == 1); /* only headings: stays, and returns */
    CHECK(browse_pick(&b, 0, 1) == 0);
    CHECK(browse_pick(&b, 9, -1) == 1);
    static const char* const diff[] = {"#Staged", "M a", "#Changes", "#X", "U b"};
    set_items(&b, diff, 5);
    CHECK(browse_pick(&b, 0, 1) == 1);
    CHECK(browse_pick(&b, 0, -1) == 1); /* nothing above: the first entry below */
    CHECK(browse_pick(&b, 2, 1) == 4);
    CHECK(browse_pick(&b, 3, -1) == 1);
    CHECK(browse_pick(&b, 200, 1) == 4); /* past the end (a shorter page came) */
    static const char* const tail[] = {"x", "#A", "#B"};
    set_items(&b, tail, 3);
    CHECK(browse_pick(&b, 1, 1) == 0); /* nothing below: back up */
    b.n = 0;
    CHECK(browse_pick(&b, 5, 1) == 0);
}

/* The agent's mark: the long names by prefix, "pi" only as a whole word. */
static void test_agent_kind(void) {
    static const struct {
        const char* name;
        AgentKind kind;
    } table[] = {
        {"claude", AgentClaude},   {"claude-code", AgentClaude}, {"cursor", AgentCursor},
        {"codex", AgentCodex},     {"openai", AgentCodex},       {"gemini", AgentGemini},
        {"copilot", AgentCopilot}, {"windsurf", AgentWindsurf},  {"pi", AgentPi},
        {"pi-agent", AgentPi},     {"pi:1a2b", AgentPi},         {"pi ", AgentPi},
        {"pilot", AgentGeneric},   {"pipeline", AgentGeneric},   {"pi2", AgentGeneric},
        {"Pi", AgentGeneric},      {"p", AgentGeneric},          {"", AgentGeneric},
        {"agent", AgentGeneric},   {"claud", AgentGeneric},      {"xclaude", AgentGeneric},
    };
    for(size_t i = 0; i < sizeof(table) / sizeof(table[0]); i++) {
        AgentKind k = agent_kind(table[i].name);
        if(k != table[i].kind) fprintf(stderr, "  agent_kind(\"%s\") = %d\n", table[i].name, k);
        CHECK(k == table[i].kind);
    }
    CHECK(agent_kind(NULL) == AgentGeneric);
}

/* random input for the moved helpers: never out of range, never stuck */
static void test_fuzz_helpers(void) {
    srand(20261212u);
    Browse b;
    for(int it = 0; it < 20000; it++) {
        memset(&b, 0, sizeof(b));
        b.n = (uint8_t)(rand() % (BROWSE_MAX + 3));
        for(int i = 0; i < BROWSE_MAX; i++)
            snprintf(b.items[i], sizeof(b.items[i]), "%s", rand() % 2 ? "#h" : "f");
        uint8_t c = browse_pick(&b, (uint8_t)(rand() % 256), rand() % 3 - 1);
        uint8_t n = b.n < BROWSE_MAX ? b.n : BROWSE_MAX;
        CHECK(n == 0 ? c == 0 : c < n);
        bool any = false;
        for(int i = 0; i < n; i++)
            any = any || b.items[i][0] != '#';
        if(any) CHECK(b.items[c][0] != '#');

        uint8_t lines = (uint8_t)(rand() % 256), vis = (uint8_t)(rand() % 12);
        uint8_t s = scroll_move((uint8_t)(rand() % 256), lines, vis, rand() % 3 - 1);
        CHECK(s <= scroll_max(lines, vis));

        unsigned rows = (unsigned)(rand() % 40), visible = (unsigned)(rand() % 10) + 1;
        uint8_t cur = (uint8_t)(rand() % 64), top = (uint8_t)(rand() % 64);
        list_window(&cur, &top, rows, visible);
        CHECK(rows == 0 || cur < rows);
        CHECK(top <= cur || rows == 0);
        CHECK(rows == 0 || cur < top + visible);

        char dir[CWD_LEN + 8], name[BROWSE_NAME_LEN + 4], out[CWD_LEN + 1];
        size_t dl = (size_t)(rand() % (CWD_LEN + 4));
        size_t nl = (size_t)(rand() % (BROWSE_NAME_LEN + 2));
        for(size_t i = 0; i < dl; i++)
            dir[i] = "ab/"[rand() % 3];
        dir[dl] = 0;
        for(size_t i = 0; i < nl; i++)
            name[i] = "xy/"[rand() % 3];
        name[nl] = 0;
        size_t got = path_join(dir, name, out, sizeof(out));
        CHECK(got == strlen(out) && got <= CWD_LEN);
        path_parent(out, out, sizeof(out)); /* in place is allowed */
        CHECK(strlen(out) <= CWD_LEN);
    }
}

int main(void) {
    struct {
        const char* name;
        void (*fn)(void);
    } tests[] = {
        {"parse_every_key", test_parse_every_key},
        {"missing_sid", test_missing_sid},
        {"ignored_input", test_ignored_input},
        {"state_parsing", test_state_parsing},
        {"key_is", test_key_is},
        {"truncation", test_truncation},
        {"unescape", test_unescape},
        {"opts", test_opts},
        {"remove", test_remove},
        {"ask_cancel", test_ask_cancel},
        {"eviction", test_eviction},
        {"session_helpers", test_session_helpers},
        {"list_order", test_list_order},
        {"format_reply", test_format_reply},
        {"apply_reply", test_apply_reply},
        {"wrap", test_wrap},
        {"quiet", test_quiet},
        {"night", test_night},
        {"meta", test_meta},
        {"ignored_count", test_ignored_count},
        {"parse_uint", test_parse_uint},
        {"tab_numbers", test_tab_numbers},
        {"tab_strings", test_tab_strings},
        {"tab_sticky", test_tab_sticky},
        {"subdone", test_subdone},
        {"msg_ev", test_msg_ev},
        {"turn_tokens", test_turn_tokens},
        {"browse_pages", test_browse_pages},
        {"launch_list", test_launch_list},
        {"launch_result", test_launch_result},
        {"format_age", test_format_age},
        {"reset_and_cwd", test_reset_and_cwd},
        {"plan_and_cost", test_plan_and_cost},
        {"describe_tab_keys", test_describe_tab_keys},
        {"parse_ir", test_parse_ir},
        {"hw_ops", test_hw_ops},
        {"badge", test_badge},
        {"format_hw", test_format_hw},
        {"fuzz", test_fuzz},
        {"fuzz_hw", test_fuzz_hw},
        {"body_escaped_full", test_body_escaped_full},
        {"empty_opts", test_empty_opts},
        {"last_gone", test_last_gone},
        {"wrap_chars", test_wrap_chars},
        {"scroll_window", test_scroll_and_window},
        {"paths", test_paths},
        {"browse_pick", test_browse_pick},
        {"agent_kind", test_agent_kind},
        {"fuzz_helpers", test_fuzz_helpers},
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
