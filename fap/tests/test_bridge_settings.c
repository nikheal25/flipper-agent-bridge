/* Host tests for bridge_settings (no firmware needed). Build and run with tests/run.sh.
 *
 * Same tiny runner as test_bridge_msg.c: CHECK(cond) counts failures, main exits non-zero if any
 * check failed.
 */
#include "bridge_settings.h"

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

/* The file the app writes for the defaults, in settings order. */
static const char* const DEFAULT_TEXT = "# Agent Bridge settings\n"
                                        "sound=on\n"
                                        "vibro=on\n"
                                        "led=on\n"
                                        "wake=on\n"
                                        "sort=newest\n"
                                        "link_lost=30s\n"
                                        "open_on=home\n"
                                        "banner=buzz\n"
                                        "nfc=off\n"
                                        "ir_remote=off\n"
                                        "night=off\n"
                                        "silent=off\n"
                                        "ev_question=all\n"
                                        "ev_done=all\n"
                                        "ev_failed=all\n"
                                        "ev_attention=all\n"
                                        "ev_update=off\n"
                                        "ev_tool=off\n"
                                        "ev_task=off\n"
                                        "ev_subagent=all\n"
                                        "ev_subagent_done=off\n"
                                        "ev_session=off\n"
                                        "ev_link_lost=light\n"
                                        "remind_every=2m\n"
                                        "remind_max=3\n"
                                        "remind_light=5m\n"
                                        "remind_led=yellow\n";

static unsigned parse(const char* text, BridgeSettings* s) {
    return settings_parse(text, strlen(text), s);
}

/* settings from a 4-bit mask: bit i = toggle i; everything else at its default */
static BridgeSettings from_mask(unsigned mask) {
    BridgeSettings s;
    settings_defaults(&s);
    for(unsigned i = 0; i < SETTINGS_TOGGLES; i++)
        settings_set(&s, i, (mask >> i) & 1u);
    return s;
}

static bool is_default(const BridgeSettings* s) {
    BridgeSettings d;
    settings_defaults(&d);
    return settings_equal(s, &d);
}

static bool plan_eq(NotifyPlan a, NotifyPlan b) {
    return a.led == b.led && a.blink == b.blink && a.vibro == b.vibro && a.sound == b.sound &&
           a.wake == b.wake;
}

static const NotifyPlan NONE =
    {NotifyLedNone, NotifyBlinkNone, NotifyVibroNone, NotifySoundNone, false};

/* ---------- settings ------------------------------------------------------------------ */

static void test_defaults(void) {
    BridgeSettings s;
    memset(&s, 0xA5, sizeof(s));
    settings_defaults(&s);
    CHECK(s.sound && s.vibro && s.led && s.wake);
    CHECK(s.sort == SortNewest && s.link_lost == LinkLost30s);
    CHECK(settings_order(&s) == OrderNewest && settings_link_lost_seconds(&s) == 30);
    CHECK(settings_level(&s, NotifyEvQuestion) == LevelAll);
    CHECK(settings_level(&s, NotifyEvDone) == LevelAll);
    CHECK(settings_level(&s, NotifyEvFailed) == LevelAll);
    CHECK(settings_level(&s, NotifyEvAttention) == LevelAll);
    CHECK(settings_level(&s, NotifyEvUpdate) == LevelOff);
    CHECK(settings_level(&s, NotifyEvTool) == LevelOff);
    CHECK(settings_level(&s, NotifyEvTask) == LevelOff);
    CHECK(settings_level(&s, NotifyEvSubagent) == LevelAll);
    CHECK(settings_level(&s, NotifyEvSubagentDone) == LevelOff);
    CHECK(settings_open_on(&s, true) && !settings_open_on(&s, false)); /* from home */
    CHECK(settings_open_on(NULL, true) && !settings_open_on(NULL, false));
    CHECK(settings_banner_shows(&s, true) && !settings_banner_shows(&s, false)); /* buzz+sound */
    CHECK(settings_banner_shows(NULL, true) && !settings_banner_shows(NULL, false));
    /* the readers are off until the owner turns them on */
    CHECK(!s.nfc && !s.ir_remote && !settings_nfc(&s) && !settings_ir_remote(&s));
    CHECK(!settings_nfc(NULL) && !settings_ir_remote(NULL));
    CHECK_STR(notify_event_label(NotifyEvSubagent), "Subagent start");
    CHECK_STR(notify_event_label(NotifyEvQuiet), "");
    CHECK_STR(notify_event_label(NotifyEvCount), "");
    CHECK(settings_level(&s, NotifyEvSession) == LevelOff);
    CHECK(settings_level(&s, NotifyEvLinkLost) == LevelLight);
    CHECK(remind_every_seconds(&s) == 120 && remind_max_count(&s) == 3);
    CHECK(remind_light_seconds(&s) == 300 && remind_led(&s) == NotifyLedYellow);
    CHECK(remind_every_seconds(NULL) == 120 && remind_max_count(NULL) == 3);
    CHECK(remind_light_seconds(NULL) == 300 && remind_led(NULL) == NotifyLedYellow);
    CHECK(settings_level(&s, NotifyEvQuiet) == LevelOff); /* not configurable: always off */
    CHECK(settings_level(&s, NotifyEvNone) == LevelOff);
    CHECK(settings_level(&s, NotifyEvCount) == LevelOff);
    CHECK(settings_level(NULL, NotifyEvDone) == LevelOff);
    settings_defaults(NULL); /* no crash */

    /* parse starts from the defaults whatever the struct held */
    memset(&s, 0, sizeof(s));
    CHECK(settings_parse(NULL, 0, &s) == 0);
    CHECK(is_default(&s));
    memset(&s, 0, sizeof(s));
    CHECK(settings_parse("", 0, &s) == 0);
    CHECK(is_default(&s));
    CHECK(settings_parse("sound=0\n", 8, NULL) == 0);

    char out[SETTINGS_TEXT_MAX];
    settings_defaults(&s);
    CHECK(settings_format(&s, out, sizeof(out)) == strlen(DEFAULT_TEXT));
    CHECK_STR(out, DEFAULT_TEXT);
    char desc[SETTINGS_DESC_LEN];
    size_t n = settings_describe(&s, desc, sizeof(desc));
    CHECK(n + 1 < sizeof(desc) && n == strlen(desc));
    CHECK(
        strstr(
            desc,
            "sound=on vibro=on led=on wake=on sort=newest link_lost=30s open_on=home banner=buzz nfc=off ir_remote=off night=off silent=off ev_question=all") ==
        desc);
    CHECK(strstr(desc, " ev_tool=off ") != NULL && strstr(desc, " ev_link_lost=light") != NULL);
}

static void test_accessors(void) {
    static const char* const keys[SETTINGS_COUNT] = {
        "sound",
        "vibro",
        "led",
        "wake",
        "sort",
        "link_lost",
        "open_on",
        "banner",
        "nfc",
        "ir_remote",
        "night",
        "silent",
        "ev_question",
        "ev_done",
        "ev_failed",
        "ev_attention",
        "ev_update",
        "ev_tool",
        "ev_task",
        "ev_subagent",
        "ev_subagent_done",
        "ev_session",
        "ev_link_lost",
        "remind_every",
        "remind_max",
        "remind_light",
        "remind_led"};
    static const char* const labels[SETTINGS_COUNT] = {
        "Sound",          "Vibration",     "LED",          "Wake screen", "List order",
        "Link lost",      "Open alerts",   "Alert banner", "NFC",         "IR remote",
        "Night mode",     "Silence",       "Question",      "Done",         "Failed",      "Needs you",
        "Update",         "Tool call",     "New task",     "Subagent start", "Subagent done",
        "Session open",   "Link lost",     "Buzz again",   "Buzz at most", "Keep blinking",
        "Blink colour"};
    static const unsigned choices[SETTINGS_COUNT] = {
        2,
        2,
        2,
        2,
        SortCount,
        LinkLostCount,
        OpenCount,
        BannerCount,
        2,
        2,
        2,
        2,
        LevelCount,
        LevelCount,
        LevelCount,
        LevelCount,
        LevelCount,
        LevelCount,
        LevelCount,
        LevelCount,
        LevelCount,
        LevelCount,
        LevelCount,
        RemindEveryCount,
        RemindMaxCount,
        RemindLightCount,
        NotifyLedCount};
    CHECK(SETTINGS_COUNT == 27 && SettingEvent == 12 && NOTIFY_EV_SETTINGS == 11);
    CHECK(SettingNfc == 8 && SettingIrRemote == 9 && SettingNight == 10 && SettingSilent == 11);
    CHECK(SettingEvent == SETTINGS_TOGGLES + SETTINGS_GENERAL_CHOICES);
    CHECK(SettingRemindEvery == 23 && SettingRemindLed == 26);
    for(unsigned i = 0; i < SETTINGS_COUNT; i++) {
        CHECK_STR(settings_key(i), keys[i]);
        CHECK_STR(settings_label(i), labels[i]);
        CHECK(settings_choices(i) == choices[i]);
    }
    /* the groups cover every setting once, in order, but Silence: a row of the first page */
    CHECK_STR(settings_group_label(GroupGeneral), "General");
    CHECK_STR(settings_group_label(GroupAlerts), "Alerts");
    CHECK_STR(settings_group_label(GroupReminder), "Question reminder");
    CHECK_STR(settings_group_label(GroupCount), "");
    CHECK(settings_group_first(GroupCount) == 0 && settings_group_count(GroupCount) == 0);
    unsigned next = 0;
    for(unsigned g = 0; g < GroupCount; g++) {
        CHECK(settings_group_first(g) == next);
        CHECK(settings_group_count(g) > 0);
        next += settings_group_count(g);
        if(next == SettingSilent) next++;
    }
    CHECK(next == SETTINGS_COUNT);
    CHECK_STR(settings_key(SETTINGS_COUNT), "");
    CHECK_STR(settings_label(SETTINGS_COUNT), "");
    CHECK_STR(settings_key(UINT32_MAX), "");
    CHECK(settings_choices(SETTINGS_COUNT) == 0);
    for(unsigned ev = NOTIFY_EV_FIRST; ev <= NOTIFY_EV_LAST; ev++) {
        CHECK(settings_event_index((NotifyEvent)ev) == (int)(SettingEvent + ev - NOTIFY_EV_FIRST));
    }
    CHECK(settings_event_index(NotifyEvNone) == -1 && settings_event_index(NotifyEvQuiet) == -1);
    CHECK(settings_event_index(NotifyEvCount) == -1);

    BridgeSettings s;
    settings_defaults(&s);
    CHECK(settings_get(&s, SettingSound) == 1u);
    settings_next(&s, SettingSound);
    CHECK(!s.sound && settings_get(&s, SettingSound) == 0u);
    settings_next(&s, SettingSound);
    CHECK(s.sound);
    settings_set(&s, SettingVibro, 0);
    CHECK(!s.vibro);
    CHECK(s.sound && s.led && s.wake); /* the others untouched */
    settings_set(&s, SettingVibro, 7); /* a toggle takes any non-zero as on */
    CHECK(s.vibro && settings_get(&s, SettingVibro) == 1u);

    /* event rows reach their own level and nothing else */
    int tool = settings_event_index(NotifyEvTool);
    settings_set(&s, (unsigned)tool, LevelAll);
    CHECK(
        settings_level(&s, NotifyEvTool) == LevelAll &&
        settings_level(&s, NotifyEvTask) == LevelOff);
    for(unsigned v = 0; v < LevelCount; v++) {
        settings_set(&s, (unsigned)tool, v);
        CHECK(
            settings_get(&s, (unsigned)tool) == v &&
            settings_level(&s, NotifyEvTool) == (NotifyLevel)v);
        CHECK_STR(settings_value_word((unsigned)tool, v), notify_level_name((NotifyLevel)v));
    }
    CHECK_STR(settings_value_label((unsigned)tool, LevelLightBuzz), "light+buzz");
    CHECK_STR(settings_value_label((unsigned)tool, LevelAll), "all");

    /* each index reaches exactly its own field */
    for(unsigned i = 0; i < SETTINGS_COUNT; i++) {
        BridgeSettings t, base;
        settings_defaults(&t);
        settings_defaults(&base);
        settings_next(&t, i);
        for(unsigned j = 0; j < SETTINGS_COUNT; j++) {
            CHECK((settings_get(&t, j) != settings_get(&base, j)) == (i == j));
        }
        CHECK(!settings_equal(&t, &base));
        unsigned n = settings_choices(i);
        for(unsigned k = 1; k < n; k++)
            settings_next(&t, i); /* a full cycle wraps */
        CHECK(settings_equal(&t, &base));
    }

    /* out of range and NULL: nothing changes, nothing crashes */
    BridgeSettings before = s;
    settings_set(&s, SETTINGS_COUNT, 0);
    settings_next(&s, SETTINGS_COUNT);
    settings_next(&s, UINT32_MAX);
    settings_set(&s, SettingSort, SortCount);
    settings_set(&s, SettingLinkLost, 200);
    settings_set(&s, (unsigned)tool, LevelCount);
    CHECK(settings_equal(&s, &before));
    CHECK(!settings_get(&s, SETTINGS_COUNT));
    CHECK(!settings_get(NULL, 0));
    settings_set(NULL, 0, 1);
    settings_next(NULL, 0);
    CHECK_STR(settings_value_word(SETTINGS_COUNT, 0), "");
    CHECK_STR(settings_value_label(SettingSort, SortCount), "");
    CHECK_STR(settings_value_word(SettingSound, 2), "");

    /* equal */
    for(unsigned a = 0; a < 16; a++) {
        for(unsigned b = 0; b < 16; b++) {
            BridgeSettings x = from_mask(a), y = from_mask(b);
            CHECK(settings_equal(&x, &y) == (a == b));
        }
    }
    CHECK(settings_equal(NULL, NULL));
    CHECK(!settings_equal(&s, NULL));
    CHECK(!settings_equal(NULL, &s));
}

/* ---------- parse -------------------------------------------------------------------- */

static void test_parse_values(void) {
    BridgeSettings s;
    CHECK(parse("sound=0\nvibro=0\nled=0\nwake=0\n", &s) == 4);
    CHECK(!s.sound && !s.vibro && !s.led && !s.wake);

    /* every spelling of on and off, any case */
    const char* ons[] = {"1", "on", "ON", "On", "true", "TRUE", "True", "yes", "YES", "yEs"};
    const char* offs[] = {"0", "off", "OFF", "Off", "false", "FALSE", "no", "NO", "nO"};
    char line[64];
    for(size_t i = 0; i < sizeof(ons) / sizeof(ons[0]); i++) {
        snprintf(line, sizeof(line), "wake=%s\n", ons[i]);
        CHECK(parse(line, &s) == 1);
        CHECK(s.wake);
    }
    for(size_t i = 0; i < sizeof(offs) / sizeof(offs[0]); i++) {
        snprintf(line, sizeof(line), "sound=%s\n", offs[i]);
        CHECK(parse(line, &s) == 1);
        CHECK(!s.sound);
        CHECK(s.vibro && s.led && s.wake); /* the rest stay default */
    }

    /* keys any case; spaces, tabs and CR around keys and values; CRLF; no final newline */
    CHECK(parse("  SOUND \t=\t off \r\nVibro=OFF\r\n\tLed = 0\r\nWAKE=no", &s) == 4);
    CHECK(!s.sound && !s.vibro && !s.led && !s.wake);

    /* comments and blank lines */
    CHECK(parse("# sound=0\n; vibro=0\n\n   \n\r\n  # led=0\nwake=0\n", &s) == 1);
    CHECK(s.sound && s.vibro && s.led && !s.wake);

    /* the last good line wins; a bad later line keeps the earlier good value */
    CHECK(parse("sound=0\nsound=1\nsound=0\n", &s) == 3);
    CHECK(!s.sound);
    CHECK(parse("vibro=0\nvibro=maybe\n", &s) == 1);
    CHECK(!s.vibro);
    CHECK(parse("led=off\nled=\n", &s) == 1);
    CHECK(!s.led);

    /* a value may hold '=' only as junk: "wake==0" has value "=0" */
    CHECK(parse("wake==0\n", &s) == 0);
    CHECK(s.wake);

    /* the file the app writes */
    CHECK(parse(DEFAULT_TEXT, &s) == SETTINGS_COUNT);
    CHECK(is_default(&s));
}

static void test_choices(void) {
    BridgeSettings s;
    /* words, any case; the choice index follows */
    CHECK(
        parse("sort=active\n", &s) == 1 && s.sort == SortActive &&
        settings_order(&s) == OrderActive);
    CHECK(
        parse("SORT = Newest\n", &s) == 1 && s.sort == SortNewest &&
        settings_order(&s) == OrderNewest);
    CHECK(parse("link_lost=stay\n", &s) == 1 && s.link_lost == LinkLostStay);
    CHECK(settings_link_lost_seconds(&s) == 0);
    CHECK(parse("link_lost=10S\n", &s) == 1 && settings_link_lost_seconds(&s) == 10);
    CHECK(parse("link_lost=2m\n", &s) == 1 && settings_link_lost_seconds(&s) == 120);
    CHECK(parse("link_lost=30s\n", &s) == 1 && settings_link_lost_seconds(&s) == 30);
    CHECK(settings_link_lost_seconds(NULL) == 30 && settings_order(NULL) == OrderNewest);
    CHECK(parse("ev_tool=OFF\nev_question=Light+Buzz\nev_done=buzz\n", &s) == 3);
    CHECK(settings_level(&s, NotifyEvTool) == LevelOff);
    CHECK(settings_level(&s, NotifyEvQuestion) == LevelLightBuzz);
    CHECK(settings_level(&s, NotifyEvDone) == LevelBuzz);
    CHECK(settings_level(&s, NotifyEvFailed) == LevelAll); /* untouched */
    /* alert banner */
    CHECK(parse("banner=all\n", &s) == 1 && settings_banner_shows(&s, false));
    CHECK(parse("banner=off\n", &s) == 1 && !settings_banner_shows(&s, true));
    CHECK(parse("banner=on\n", &s) == 0 && is_default(&s));
    /* the readers: on/off rows of General, each reaching its own field */
    CHECK(parse("nfc=on\n", &s) == 1 && settings_nfc(&s) && !settings_ir_remote(&s));
    CHECK(parse("ir_remote=on\n", &s) == 1 && settings_ir_remote(&s) && !settings_nfc(&s));
    CHECK(parse("NFC = 1\r\nIR_Remote=yes\n", &s) == 2 && s.nfc && s.ir_remote);
    CHECK(parse("nfc=on\nnfc=off\nir_remote=on\nir_remote=0\n", &s) == 4 && is_default(&s));
    CHECK(parse("nfc=maybe\nir_remote=\nir=on\nnfc_on=1\n", &s) == 0 && is_default(&s));
    CHECK(parse("nfc=on\nnfc=2\n", &s) == 1 && s.nfc); /* a bad later line keeps the good one */
    CHECK_STR(settings_value_word(SettingNfc, 0), "off");
    CHECK_STR(settings_value_word(SettingIrRemote, 1), "on");
    CHECK_STR(settings_value_label(SettingNfc, 1), "on");
    CHECK_STR(settings_value_label(SettingIrRemote, 0), "off");
    /* open alerts */
    CHECK(
        parse("open_on=ALWAYS\n", &s) == 1 && settings_open_on(&s, false) &&
        settings_open_on(&s, true));
    CHECK(
        parse("open_on=never\n", &s) == 1 && !settings_open_on(&s, false) &&
        !settings_open_on(&s, true));
    CHECK(
        parse("open_on=home\n", &s) == 1 && !settings_open_on(&s, false) &&
        settings_open_on(&s, true));
    CHECK(parse("open_on=on\n", &s) == 0 && is_default(&s));
    /* the reminder */
    CHECK(
        parse("remind_every=off\nremind_max=5\nremind_light=always\nremind_led=Magenta\n", &s) ==
        4);
    CHECK(remind_every_seconds(&s) == 0 && remind_max_count(&s) == 5);
    CHECK(remind_light_seconds(&s) == UINT32_MAX && remind_led(&s) == NotifyLedMagenta);
    CHECK(parse("remind_every=1m\nremind_max=1\nremind_light=off\nremind_led=none\n", &s) == 4);
    CHECK(remind_every_seconds(&s) == 60 && remind_max_count(&s) == 1);
    CHECK(
        remind_light_seconds(&s) == 0 &&
        remind_led(&s) == NotifyLedYellow); /* none: not invisible */
    CHECK(parse("remind_every=5m\nremind_light=1m\n", &s) == 2);
    CHECK(remind_every_seconds(&s) == 300 && remind_light_seconds(&s) == 60);
    CHECK(parse("remind_light=2m\n", &s) == 1 && remind_light_seconds(&s) == 120);

    /* anything else is a bad value: skipped, the default kept */
    const char* bad[] = {
        "sort=1\n",
        "sort=on\n",
        "sort=newest first\n",
        "sort=\n",
        "sort=active!\n",
        "link_lost=30\n",
        "link_lost=0\n",
        "link_lost=off\n",
        "link_lost=2min\n",
        "link_lost=stay open\n",
        "ev_tool=on\n",
        "ev_tool=1\n",
        "ev_tool=light buzz\n",
        "ev_tool=lights\n",
        "ev_quiet=all\n",
        "ev_none=all\n",
        "ev_=all\n",
        "quiet_buzz=on\n",
        "remind_every=2\n",
        "remind_every=2min\n",
        "remind_max=4\n",
        "remind_max=0\n",
        "remind_light=forever\n",
        "remind_led=orange\n",
        "remind_led=\n"};
    for(size_t i = 0; i < sizeof(bad) / sizeof(bad[0]); i++) {
        CHECK(parse(bad[i], &s) == 0);
        CHECK(is_default(&s));
    }
    /* a bad later line keeps the earlier good value */
    CHECK(parse("sort=active\nsort=2\n", &s) == 1 && s.sort == SortActive);

    /* the words and labels of every value; next wraps around */
    static const char* const sort_words[SortCount] = {"newest", "active"};
    static const char* const sort_labels[SortCount] = {"Newest first", "Active first"};
    static const char* const link_words[LinkLostCount] = {"10s", "30s", "2m", "stay"};
    static const char* const link_labels[LinkLostCount] = {
        "close 10 s", "close 30 s", "close 2 min", "stay open"};
    static const char* const level_words[LevelCount] = {
        "off", "light", "buzz", "light+buzz", "all"};
    for(unsigned v = 0; v < SortCount; v++) {
        CHECK_STR(settings_value_word(SettingSort, v), sort_words[v]);
        CHECK_STR(settings_value_label(SettingSort, v), sort_labels[v]);
    }
    for(unsigned v = 0; v < LinkLostCount; v++) {
        CHECK_STR(settings_value_word(SettingLinkLost, v), link_words[v]);
        CHECK_STR(settings_value_label(SettingLinkLost, v), link_labels[v]);
    }
    for(unsigned v = 0; v < LevelCount; v++) {
        CHECK_STR(settings_value_word(SettingEvent, v), level_words[v]);
        CHECK_STR(notify_level_name((NotifyLevel)v), level_words[v]);
    }
    CHECK_STR(notify_level_name(LevelCount), "?");
    CHECK_STR(settings_value_word(SettingSound, 1), "on");
    CHECK_STR(settings_value_word(SettingSound, 0), "off");
    settings_defaults(&s);
    for(unsigned v = 0; v < LinkLostCount; v++) {
        CHECK(settings_get(&s, SettingLinkLost) == (LinkLost30s + v) % LinkLostCount);
        settings_next(&s, SettingLinkLost);
    }
    CHECK(s.link_lost == LinkLost30s);

    /* a stray byte in a choice field reads as its first value and formats to a valid word */
    s.link_lost = 250;
    s.level[NotifyEvTool - NOTIFY_EV_FIRST] = 99;
    CHECK(settings_get(&s, SettingLinkLost) == 0 && settings_link_lost_seconds(&s) == 10);
    CHECK(settings_level(&s, NotifyEvTool) == LevelOff);
    char out[SETTINGS_TEXT_MAX];
    CHECK(settings_format(&s, out, sizeof(out)) > 0);
    CHECK(strstr(out, "link_lost=10s\n") != NULL && strstr(out, "ev_tool=off\n") != NULL);

    /* the file round-trips every value of every setting */
    for(unsigned i = 0; i < SETTINGS_COUNT; i++) {
        for(unsigned v = 0; v < settings_choices(i); v++) {
            settings_defaults(&s);
            settings_set(&s, i, v);
            size_t n = settings_format(&s, out, sizeof(out));
            BridgeSettings back;
            CHECK(settings_parse(out, n, &back) == SETTINGS_COUNT);
            CHECK(settings_equal(&s, &back));
            CHECK(settings_get(&back, i) == v);
        }
    }
}

static void test_parse_corrupt(void) {
    BridgeSettings s;
    /* unknown keys, near-miss keys and bad values: nothing applied, defaults kept */
    const char* bad[] = {
        "volume=0\n",
        "sounds=0\n",
        "soun=0\n",
        "sound2=0\n",
        "s ound=0\n",
        "ev tool=off\n",
        "evtool=off\n",
        "sound=2\n",
        "sound=-1\n",
        "sound=01\n",
        "sound=1x\n",
        "sound=on!\n",
        "sound=o n\n",
        "sound=onn\n",
        "sound=\n",
        "sound\n",
        "=0\n",
        "=\n",
        "sound 0\n",
        "sound:0\n",
        "\"sound\"=0\n",
        "sound=\"0\"\n",
        "sound=0 # off\n",
        "\xef\xbb\xbfsound=0\n", /* a UTF-8 byte order mark glued to the key */
        "\x80\xff\x01\x7f=\x80\n",
    };
    for(size_t i = 0; i < sizeof(bad) / sizeof(bad[0]); i++) {
        CHECK(parse(bad[i], &s) == 0);
        CHECK(is_default(&s));
    }

    /* NUL bytes inside a line never match, and never end the scan */
    const char nul[] = "sound=0\0\nvi\0bro=0\nled=0\nwake\0=0\nev_tool=off";
    CHECK(settings_parse(nul, sizeof(nul) - 1, &s) == 2);
    CHECK(s.sound && s.vibro && !s.led && s.wake && settings_level(&s, NotifyEvTool) == LevelOff);

    /* a long garbage line between good ones */
    char big[3000];
    size_t used = (size_t)snprintf(big, sizeof(big), "led=0\n");
    for(int i = 0; i < 2000; i++)
        big[used++] = (char)('a' + i % 26);
    used += (size_t)snprintf(big + used, sizeof(big) - used, "=1\nwake=0\n");
    CHECK(settings_parse(big, used, &s) == 2);
    CHECK(!s.led && !s.wake && s.sound);

    /* len shorter than the string: only those bytes are read */
    CHECK(settings_parse("sound=0\nvibro=0\n", 8, &s) == 1);
    CHECK(!s.sound && s.vibro);
    CHECK(settings_parse("sound=0", 6, &s) == 0); /* "sound=" */
    CHECK(s.sound);

    /* only newlines, only '=', only spaces */
    char junk[200];
    memset(junk, '\n', sizeof(junk));
    CHECK(settings_parse(junk, sizeof(junk), &s) == 0);
    memset(junk, '=', sizeof(junk));
    CHECK(settings_parse(junk, sizeof(junk), &s) == 0);
    memset(junk, ' ', sizeof(junk));
    CHECK(settings_parse(junk, sizeof(junk), &s) == 0);
    CHECK(is_default(&s));
}

static void test_whole_lines(void) {
    CHECK(settings_whole_lines("sound=0\nvib", 11) == 8);
    CHECK(settings_whole_lines("sound=0\n", 8) == 8);
    CHECK(settings_whole_lines("sound=0", 7) == 0);
    CHECK(settings_whole_lines("\n", 1) == 1);
    CHECK(settings_whole_lines("", 0) == 0);
    CHECK(settings_whole_lines(NULL, 10) == 0);

    /* a read cut in the middle of "ev_tool=off": the cut line is dropped, not misread */
    BridgeSettings s;
    const char* text = "sound=0\nev_tool=off\n";
    size_t cut = strlen("sound=0\nev_tool="); /* a full buffer ending here */
    CHECK(settings_parse(text, settings_whole_lines(text, cut), &s) == 1);
    CHECK(!s.sound && settings_level(&s, NotifyEvTool) == LevelOff);
}

/* ---------- format ------------------------------------------------------------------- */

static void test_round_trip(void) {
    char out[SETTINGS_TEXT_MAX];
    for(unsigned mask = 0; mask < 16; mask++) {
        BridgeSettings s = from_mask(mask);
        size_t n = settings_format(&s, out, sizeof(out));
        CHECK(n > 0);
        CHECK(n == strlen(out));
        CHECK(n < SETTINGS_TEXT_MAX);
        CHECK(out[n - 1] == '\n');
        BridgeSettings back;
        CHECK(settings_parse(out, n, &back) == SETTINGS_COUNT);
        CHECK(settings_equal(&s, &back));

        /* describe: one line, every key, bounded */
        char desc[SETTINGS_DESC_LEN];
        size_t d = settings_describe(&s, desc, sizeof(desc));
        CHECK(d == strlen(desc));
        CHECK(d < SETTINGS_DESC_LEN);
        CHECK(strchr(desc, '\n') == NULL);
        for(unsigned i = 0; i < SETTINGS_COUNT; i++) {
            char want[40];
            snprintf(
                want,
                sizeof(want),
                "%s=%s",
                settings_key(i),
                settings_value_word(i, settings_get(&s, i)));
            CHECK(strstr(desc, want) != NULL);
        }
    }
    /* the longest file of all (the longest word of every setting) still leaves room */
    BridgeSettings longest = from_mask(0);
    longest.sort = SortActive;
    longest.link_lost = LinkLostStay;
    for(unsigned ev = NOTIFY_EV_FIRST; ev <= NOTIFY_EV_LAST; ev++)
        longest.level[ev - NOTIFY_EV_FIRST] = LevelLightBuzz;
    longest.remind_light = RemindLightAlways;
    longest.remind_led = NotifyLedMagenta;
    size_t n = settings_format(&longest, out, sizeof(out));
    CHECK(n + 1 < SETTINGS_TEXT_MAX && n == strlen(out));
    CHECK(
        strstr(out, "sound=off\nvibro=off\nled=off\nwake=off\nsort=active\nlink_lost=stay\n") !=
        NULL);
    CHECK(strstr(out, "ev_subagent_done=light+buzz\n") != NULL);
    char desc[SETTINGS_DESC_LEN];
    size_t d = settings_describe(&longest, desc, sizeof(desc));
    CHECK(d + 1 < SETTINGS_DESC_LEN && d == strlen(desc));
    CHECK(strstr(desc, " ev_link_lost=light+buzz") != NULL);
}

static void test_format_caps(void) {
    BridgeSettings s;
    settings_defaults(&s);
    size_t need = strlen(DEFAULT_TEXT);
    char out[SETTINGS_TEXT_MAX];

    /* exactly enough (text + NUL) works; one byte less gives nothing at all */
    CHECK(settings_format(&s, out, need + 1) == need);
    CHECK_STR(out, DEFAULT_TEXT);
    memset(out, 'z', sizeof(out));
    CHECK(settings_format(&s, out, need) == 0);
    CHECK_STR(out, "");
    for(size_t cap = 1; cap <= need; cap += 7) {
        memset(out, 'z', sizeof(out));
        CHECK(settings_format(&s, out, cap) == 0);
        CHECK(out[0] == 0);
    }
    memset(out, 'z', sizeof(out));
    CHECK(settings_format(&s, out, 0) == 0);
    CHECK(out[0] == 'z'); /* cap 0: nothing written */
    CHECK(settings_format(&s, NULL, 10) == 0);
    CHECK(settings_format(NULL, out, sizeof(out)) == 0);
    CHECK_STR(out, "");

    /* describe cuts but stays terminated */
    char desc[SETTINGS_DESC_LEN];
    for(size_t cap = 1; cap <= sizeof(desc); cap++) {
        memset(desc, 'z', sizeof(desc));
        size_t n = settings_describe(&s, desc, cap);
        CHECK(n < cap);
        CHECK(strlen(desc) == n);
    }
    CHECK(settings_describe(&s, desc, 0) == 0);
    CHECK(settings_describe(&s, NULL, 5) == 0);
    CHECK(settings_describe(NULL, desc, sizeof(desc)) == 0);
    CHECK_STR(desc, "");
}

/* ---------- policy ------------------------------------------------------------------- */

/* The most every event may do, written out again here on purpose: the table in
 * bridge_settings.c must match what the docs promise (docs/protocol.md, "What buzzes when"). */
typedef struct {
    NotifyEvent ev;
    NotifyLevel level; /* the default level */
    NotifyPlan most;
} Row;

static const Row rows[] = {
    {NotifyEvNone,
     LevelOff,
     {NotifyLedNone, NotifyBlinkNone, NotifyVibroNone, NotifySoundNone, false}},
    {NotifyEvQuestion,
     LevelAll,
     {NotifyLedMagenta, NotifyBlinkDouble, NotifyVibroDouble, NotifySoundChime, true}},
    {NotifyEvDone,
     LevelAll,
     {NotifyLedGreen, NotifyBlinkShort, NotifyVibroSingle, NotifySoundSuccess, false}},
    {NotifyEvFailed,
     LevelAll,
     {NotifyLedRed, NotifyBlinkLong, NotifyVibroLong, NotifySoundError, false}},
    {NotifyEvAttention,
     LevelAll,
     {NotifyLedYellow, NotifyBlinkDouble, NotifyVibroSingle, NotifySoundWarn, false}},
    {NotifyEvUpdate,
     LevelOff,
     {NotifyLedBlue, NotifyBlinkShort, NotifyVibroSingle, NotifySoundTick, false}},
    {NotifyEvTool,
     LevelOff,
     {NotifyLedCyan, NotifyBlinkShort, NotifyVibroSingle, NotifySoundTick, false}},
    {NotifyEvTask,
     LevelOff,
     {NotifyLedWhite, NotifyBlinkShort, NotifyVibroSingle, NotifySoundNote, false}},
    {NotifyEvSubagent,
     LevelAll,
     {NotifyLedBlue, NotifyBlinkDouble, NotifyVibroSingle, NotifySoundBlipUp, false}},
    {NotifyEvSubagentDone,
     LevelOff,
     {NotifyLedCyan, NotifyBlinkDouble, NotifyVibroSingle, NotifySoundBlipDown, false}},
    {NotifyEvSession,
     LevelOff,
     {NotifyLedWhite, NotifyBlinkDouble, NotifyVibroSingle, NotifySoundChirp, false}},
    {NotifyEvLinkLost,
     LevelLight,
     {NotifyLedRed, NotifyBlinkDouble, NotifyVibroLong, NotifySoundWarn, false}},
    {NotifyEvQuiet,
     LevelOff,
     {NotifyLedNone, NotifyBlinkNone, NotifyVibroNone, NotifySoundNone, false}},
};

/* The row cut down to a level and the masters, as notify_plan must do it. */
static NotifyPlan expect(NotifyPlan most, NotifyLevel level, const BridgeSettings* s) {
    NotifyPlan p = most;
    bool light = level == LevelLight || level == LevelLightBuzz || level == LevelAll;
    bool buzz = level == LevelBuzz || level == LevelLightBuzz || level == LevelAll;
    bool all = level == LevelAll;
    if(!light || !s->led) {
        p.led = NotifyLedNone;
        p.blink = NotifyBlinkNone;
    }
    if(!buzz || !s->vibro) p.vibro = NotifyVibroNone;
    if(!all || !s->sound) p.sound = NotifySoundNone;
    if(!all || !s->wake) p.wake = false;
    return p;
}

/* ---------- profiles, summaries, descriptions ------------------------------------------- */

static void test_profiles(void) {
    BridgeSettings d, s;
    settings_defaults(&d);

    /* Normal is the defaults; every preset is found again once applied, and no two are alike */
    CHECK(settings_profile(&d) == ProfileNormal && settings_alerts_profile(&d) == ProfileNormal);
    for(unsigned p = 0; p < ProfileCount; p++) {
        settings_defaults(&s);
        settings_set(&s, SettingSort, SortActive); /* not part of a profile */
        settings_set(&s, SettingBanner, BannerAll);
        settings_set(&s, SettingRemindEvery, Remind5m);
        settings_set(&s, SettingNfc, 1);
        settings_set(&s, SettingIrRemote, 1);
        settings_apply_profile(&s, (Profile)p);
        CHECK(settings_profile(&s) == (Profile)p);
        CHECK(settings_alerts_profile(&s) == (Profile)p);
        CHECK(s.nfc && s.ir_remote); /* a profile never turns a reader on or off */
        settings_set(&s, SettingNfc, 0);
        settings_set(&s, SettingIrRemote, 0);
        settings_apply_profile(&s, (Profile)p);
        CHECK(!s.nfc && !s.ir_remote);
        CHECK(settings_get(&s, SettingSort) == SortActive);
        CHECK(settings_get(&s, SettingBanner) == BannerAll);
        CHECK(settings_get(&s, SettingRemindEvery) == Remind5m);
        CHECK(settings_profile_label((Profile)p)[0] != 0);
        for(unsigned q = 0; q < p; q++) {
            BridgeSettings t;
            settings_defaults(&t);
            settings_apply_profile(&t, (Profile)q);
            settings_set(&t, SettingSort, SortActive);
            settings_set(&t, SettingBanner, BannerAll);
            settings_set(&t, SettingRemindEvery, Remind5m);
            CHECK(!settings_equal(&s, &t));
            CHECK(strcmp(settings_profile_label((Profile)p), settings_profile_label((Profile)q)));
        }
        /* a preset survives the file */
        char out[SETTINGS_TEXT_MAX];
        BridgeSettings back;
        size_t n = settings_format(&s, out, sizeof(out));
        CHECK(n > 0 && n < SETTINGS_TEXT_MAX);
        settings_parse(out, n, &back);
        CHECK(settings_equal(&s, &back) && settings_profile(&back) == (Profile)p);
        CHECK(strstr(out, "profile") == NULL); /* derived, never stored */
    }
    CHECK_STR(settings_profile_label(ProfileLoud), "Loud");
    CHECK_STR(settings_profile_label(ProfileNormal), "Normal");
    CHECK_STR(settings_profile_label(ProfileQuiet), "Quiet");
    CHECK_STR(settings_profile_label(ProfileSilent), "Silent");
    CHECK_STR(settings_profile_label(ProfileCustom), "Custom");
    CHECK_STR(settings_profile_label((Profile)99), "");
    CHECK_STR(settings_profile_desc((Profile)99), "");

    /* what the presets mean */
    settings_apply_profile(&s, ProfileLoud);
    CHECK(s.sound && s.vibro && s.led && s.wake);
    CHECK(settings_level(&s, NotifyEvUpdate) == LevelAll);
    CHECK(settings_level(&s, NotifyEvTool) == LevelLightBuzz); /* never a sound every second */
    settings_apply_profile(&s, ProfileQuiet);
    CHECK(!s.sound && s.vibro && s.led && s.wake);
    CHECK(notify_plan(NotifyEvQuestion, &s).vibro == NotifyVibroDouble);
    CHECK(notify_plan(NotifyEvQuestion, &s).wake);
    CHECK(notify_plan_empty(&(NotifyPlan){0}) && settings_level(&s, NotifyEvTool) == LevelOff);
    settings_apply_profile(&s, ProfileSilent);
    CHECK(!s.sound && !s.vibro && s.led && !s.wake);
    for(unsigned ev = NOTIFY_EV_FIRST; ev <= NOTIFY_EV_LAST; ev++) {
        NotifyPlan plan = notify_plan((NotifyEvent)ev, &s);
        CHECK(plan.vibro == NotifyVibroNone && plan.sound == NotifySoundNone && !plan.wake);
    }
    CHECK(notify_plan(NotifyEvQuestion, &s).led == NotifyLedMagenta);
    CHECK(notify_plan(NotifyEvTool, &s).led == NotifyLedNone);

    /* one changed value makes it Custom; the levels alone can still match */
    settings_defaults(&s);
    settings_set(&s, settings_event_index(NotifyEvTool), LevelLight);
    CHECK(settings_profile(&s) == ProfileCustom && settings_alerts_profile(&s) == ProfileCustom);
    settings_defaults(&s);
    settings_set(&s, SettingSound, 0);
    CHECK(settings_profile(&s) == ProfileCustom && settings_alerts_profile(&s) == ProfileNormal);
    settings_set(&s, SettingSound, 1);
    CHECK(settings_profile(&s) == ProfileNormal);
    /* the other settings never matter */
    for(unsigned i = SettingSort; i < SettingEvent; i++)
        settings_next(&s, i);
    for(unsigned i = SettingRemindEvery; i < SETTINGS_COUNT; i++)
        settings_next(&s, i);
    CHECK(settings_profile(&s) == ProfileNormal);

    /* Custom, a bad profile and NULL change nothing */
    BridgeSettings before = s;
    settings_apply_profile(&s, ProfileCustom);
    settings_apply_profile(&s, (Profile)42);
    CHECK(settings_equal(&s, &before));
    settings_apply_profile(NULL, ProfileLoud);
    CHECK(settings_profile(NULL) == ProfileCustom);
    CHECK(settings_alerts_profile(NULL) == ProfileCustom);

    /* copy_profile: the masters and the levels, nothing else */
    BridgeSettings mix;
    settings_defaults(&mix);
    settings_set(&mix, SettingVibro, 0);
    settings_set(&mix, settings_event_index(NotifyEvDone), LevelBuzz);
    settings_set(&mix, SettingSort, SortActive);
    settings_defaults(&s);
    settings_apply_profile(&s, ProfileSilent);
    settings_copy_profile(&s, &mix);
    CHECK(!s.vibro && s.sound && settings_level(&s, NotifyEvDone) == LevelBuzz);
    CHECK(settings_get(&s, SettingSort) == SortNewest);
    CHECK(settings_profile(&s) == ProfileCustom);
    settings_set(&mix, SettingSort, SortNewest);
    CHECK(settings_equal(&s, &mix));
    settings_copy_profile(NULL, &mix);
    settings_copy_profile(&s, NULL);
    CHECK(settings_equal(&s, &mix));

    /* stepping: the presets wrap; Custom is a stop only while the app holds a mix */
    CHECK(settings_profile_step(ProfileLoud, 1, false) == ProfileNormal);
    CHECK(settings_profile_step(ProfileSilent, 1, false) == ProfileLoud);
    CHECK(settings_profile_step(ProfileLoud, -1, false) == ProfileSilent);
    CHECK(settings_profile_step(ProfileNormal, -1, false) == ProfileLoud);
    CHECK(settings_profile_step(ProfileCustom, 1, false) == ProfileLoud);
    CHECK(settings_profile_step(ProfileCustom, -1, false) == ProfileSilent);
    CHECK(settings_profile_step(ProfileSilent, 1, true) == ProfileCustom);
    CHECK(settings_profile_step(ProfileCustom, 1, true) == ProfileLoud);
    CHECK(settings_profile_step(ProfileLoud, -1, true) == ProfileCustom);
    CHECK(settings_profile_step(ProfileCustom, -1, true) == ProfileSilent);
    CHECK(settings_profile_step((Profile)77, 1, true) == ProfileLoud);
    CHECK(settings_profile_step((Profile)-3, -1, false) == ProfileSilent);
    for(int has = 0; has < 2; has++) { /* a full walk in either direction comes back */
        for(int dir = -1; dir <= 1; dir += 2) {
            Profile p = ProfileNormal;
            int stops = ProfileCount + has;
            for(int k = 0; k < stops; k++) {
                p = settings_profile_step(p, dir, has);
                CHECK((int)p >= 0 && (int)p < stops);
                CHECK(k == stops - 1 ? p == ProfileNormal : p != ProfileNormal);
            }
        }
    }
}

static void test_summaries(void) {
    BridgeSettings s;
    char out[SETTINGS_SUMMARY_LEN];
    settings_defaults(&s);
    CHECK(settings_group_summary(&s, GroupGeneral, out, sizeof(out)) == 6);
    CHECK_STR(out, "all on");
    settings_group_summary(&s, GroupAlerts, out, sizeof(out));
    CHECK_STR(out, "Normal");
    settings_group_summary(&s, GroupReminder, out, sizeof(out));
    CHECK_STR(out, "2m x3");

    static const char* const one_off[SETTINGS_TOGGLES] = {
        "no sound", "no buzz", "no LED", "no wake"};
    for(unsigned i = 0; i < SETTINGS_TOGGLES; i++) {
        s = from_mask(0xFu & ~(1u << i));
        settings_group_summary(&s, GroupGeneral, out, sizeof(out));
        CHECK_STR(out, one_off[i]);
    }
    s = from_mask(0x6);
    settings_group_summary(&s, GroupGeneral, out, sizeof(out));
    CHECK_STR(out, "2 outputs off");
    s = from_mask(0);
    settings_group_summary(&s, GroupGeneral, out, sizeof(out));
    CHECK_STR(out, "4 outputs off");
    settings_group_summary(&s, GroupAlerts, out, sizeof(out)); /* by the levels alone */
    CHECK_STR(out, "Normal");

    settings_apply_profile(&s, ProfileQuiet);
    settings_group_summary(&s, GroupAlerts, out, sizeof(out));
    CHECK_STR(out, "Quiet");
    settings_group_summary(&s, GroupGeneral, out, sizeof(out));
    CHECK_STR(out, "no sound");
    settings_set(&s, settings_event_index(NotifyEvSession), LevelAll);
    settings_group_summary(&s, GroupAlerts, out, sizeof(out));
    CHECK_STR(out, "Custom");

    settings_defaults(&s);
    settings_set(&s, SettingRemindEvery, Remind5m);
    settings_set(&s, SettingRemindMax, RemindMax5);
    settings_group_summary(&s, GroupReminder, out, sizeof(out));
    CHECK_STR(out, "5m x5");
    settings_set(&s, SettingRemindEvery, RemindOff);
    settings_group_summary(&s, GroupReminder, out, sizeof(out));
    CHECK_STR(out, "blink only");
    settings_set(&s, SettingLed, 0); /* the LED master is off: the blink never runs */
    settings_group_summary(&s, GroupReminder, out, sizeof(out));
    CHECK_STR(out, "off");
    settings_set(&s, SettingLed, 1);
    settings_set(&s, SettingRemindLight, RemindLightOff);
    settings_group_summary(&s, GroupReminder, out, sizeof(out));
    CHECK_STR(out, "off");

    /* every value of every setting: the summary always fits and is printable */
    for(unsigned i = 0; i < SETTINGS_COUNT; i++) {
        for(unsigned v = 0; v < settings_choices(i); v++) {
            settings_defaults(&s);
            settings_set(&s, i, v);
            for(unsigned g = 0; g < GroupCount; g++) {
                memset(out, 'z', sizeof(out));
                size_t n = settings_group_summary(&s, g, out, sizeof(out));
                CHECK(n > 0 && n < SETTINGS_SUMMARY_LEN && strlen(out) == n);
                for(size_t k = 0; k < n; k++)
                    CHECK(out[k] >= 0x20 && out[k] <= 0x7E);
            }
        }
    }

    /* all or nothing; bad input writes "" */
    settings_defaults(&s);
    memset(out, 'z', sizeof(out));
    CHECK(settings_group_summary(&s, GroupGeneral, out, 6) == 0);
    CHECK_STR(out, "");
    CHECK(settings_group_summary(&s, GroupGeneral, out, 7) == 6);
    memset(out, 'z', sizeof(out));
    CHECK(settings_group_summary(&s, GroupCount, out, sizeof(out)) == 0);
    CHECK_STR(out, "");
    memset(out, 'z', sizeof(out));
    CHECK(settings_group_summary(NULL, GroupAlerts, out, sizeof(out)) == 0);
    CHECK_STR(out, "");
    CHECK(settings_group_summary(&s, GroupAlerts, NULL, 8) == 0);
    out[0] = 'z';
    CHECK(settings_group_summary(&s, GroupAlerts, out, 0) == 0 && out[0] == 'z');
}

/* a help line: something to read, short, plain ASCII, not ending in a full stop */
static void check_help(const char* text) {
    size_t n = strlen(text);
    CHECK(n >= 8 && n <= SETTINGS_HELP_MAX);
    for(size_t k = 0; k < n; k++)
        CHECK(text[k] >= 0x20 && text[k] <= 0x7E);
    if(n) CHECK(text[n - 1] != '.' && text[n - 1] != ' ');
}

static void test_descriptions(void) {
    for(unsigned i = 0; i < SETTINGS_COUNT; i++) {
        check_help(settings_desc(i));
        CHECK(strcmp(settings_desc(i), settings_label(i)) != 0);
        for(unsigned j = 0; j < i; j++) /* no two rows say the same */
            CHECK(strcmp(settings_desc(i), settings_desc(j)) != 0);
    }
    CHECK_STR(settings_desc(SETTINGS_COUNT), "");
    CHECK_STR(settings_desc(9999), "");
    CHECK_STR(settings_desc(SettingOpenOn), "A loud alert opens its session");
    CHECK_STR(settings_desc(SettingBanner), "Alert name across the top");
    CHECK_STR(settings_desc(SettingNfc), "Read tags: home and Launch");
    CHECK_STR(settings_desc(SettingIrRemote), "A TV remote answers questions");
    CHECK_STR(
        settings_desc((unsigned)settings_event_index(NotifyEvTool)),
        "A tool runs (once a second)");

    for(unsigned g = 0; g < GroupCount; g++)
        check_help(settings_group_desc(g));
    CHECK_STR(settings_group_desc(GroupCount), "");
    for(unsigned p = 0; p <= ProfileCustom; p++)
        check_help(settings_profile_desc((Profile)p));

    /* the first page: Profile, Silence, the three groups in order, About, Reset */
    static const char* const labels[TopCount] = {
        "Profile", "Silence", "General", "Alerts", "Question reminder", "About", "Reset to defaults"};
    static const int group_of[TopCount] = {
        -1, -1, GroupGeneral, GroupAlerts, GroupReminder, -1, -1};
    CHECK(TopSilence == 1); /* the second row: Left, Down, OK from the home list */
    CHECK_STR(settings_top_desc(TopSilence), settings_desc(SettingSilent));
    for(unsigned r = 0; r < TopCount; r++) {
        CHECK_STR(settings_top_label(r), labels[r]);
        CHECK(settings_top_group(r) == group_of[r]);
        if(r == TopProfile) {
            CHECK_STR(settings_top_desc(r), ""); /* the profile's own description shows */
        } else {
            check_help(settings_top_desc(r));
        }
        if(group_of[r] >= 0)
            CHECK_STR(settings_top_desc(r), settings_group_desc((unsigned)group_of[r]));
    }
    CHECK_STR(settings_top_label(TopCount), "");
    CHECK_STR(settings_top_desc(TopCount), "");
    CHECK(settings_top_group(TopCount) == -1);

    /* the version is one short printable word */
    CHECK(strlen(APP_VERSION) >= 1 && strlen(APP_VERSION) <= 8);
    CHECK(strchr(APP_VERSION, ' ') == NULL);
}

/* the action rows: General ends with Disconnect, the other groups have none */
static void test_actions(void) {
    for(unsigned g = 0; g < GroupCount; g++) {
        unsigned count = settings_group_count(g);
        unsigned rows = settings_group_rows(g);
        CHECK(rows == count + (g == GroupGeneral ? 1u : 0u));
        for(unsigned r = 0; r < count; r++)
            CHECK(settings_group_action(g, r) == ActionNone);
        CHECK(settings_group_action(g, rows) == ActionNone);
    }
    unsigned general = settings_group_count(GroupGeneral);
    CHECK(settings_group_action(GroupGeneral, general) == ActionDisconnect);
    CHECK(settings_group_rows(GroupCount) == 0);
    CHECK(settings_group_action(GroupCount, 0) == ActionNone);
    CHECK_STR(settings_action_text(ActionDisconnect, ActionLabel), "Disconnect");
    check_help(settings_action_text(ActionDisconnect, ActionDesc));
    CHECK_STR(settings_action_text(ActionDisconnect, ActionTitle), "Disconnect?");
    CHECK_STR(settings_action_text(ActionDisconnect, ActionLine1), "Link stays off. Reconnect:");
    CHECK_STR(settings_action_text(ActionDisconnect, ActionLine2), "flipper-bridge connect");
    /* the confirmation lines are drawn one per line, not wrapped: short enough for 124 px of the
     * small font (measured 105 and 93 px) */
    CHECK(strlen(settings_action_text(ActionDisconnect, ActionLine1)) <= 26);
    CHECK(strlen(settings_action_text(ActionDisconnect, ActionLine2)) <= 26);
    for(unsigned t = 0; t <= ActionTextCount; t++) {
        CHECK_STR(settings_action_text(ActionNone, (ActionText)t), "");
        CHECK_STR(settings_action_text(ActionCount, (ActionText)t), "");
    }
    CHECK_STR(settings_action_text(ActionDisconnect, ActionTextCount), "");
    /* an action is not a setting: the file has no key for it */
    BridgeSettings fs;
    settings_defaults(&fs);
    char text[SETTINGS_TEXT_MAX];
    CHECK(settings_format(&fs, text, sizeof(text)) > 0);
    CHECK(strstr(text, "disconnect") == NULL);
    CHECK(settings_parse("disconnect=1\n", 13, &fs) == 0);
}

static void test_plan_summary(void) {
    BridgeSettings s;
    char out[NOTIFY_SUMMARY_LEN];
    settings_defaults(&s);
    NotifyPlan plan = notify_plan(NotifyEvQuestion, &s);
    CHECK(notify_plan_summary(&plan, out, sizeof(out)) == strlen("magenta, buzz, sound, wake"));
    CHECK_STR(out, "magenta, buzz, sound, wake");
    plan = notify_plan(NotifyEvDone, &s);
    notify_plan_summary(&plan, out, sizeof(out));
    CHECK_STR(out, "green, buzz, sound");
    plan = notify_plan(NotifyEvUpdate, &s); /* off by default */
    notify_plan_summary(&plan, out, sizeof(out));
    CHECK_STR(out, "nothing: it is off");
    settings_set(&s, (unsigned)settings_event_index(NotifyEvUpdate), LevelLightBuzz);
    plan = notify_plan(NotifyEvUpdate, &s);
    notify_plan_summary(&plan, out, sizeof(out));
    CHECK_STR(out, "blue, buzz");
    settings_set(&s, (unsigned)settings_event_index(NotifyEvTool), LevelLight);
    plan = notify_plan(NotifyEvTool, &s);
    notify_plan_summary(&plan, out, sizeof(out));
    CHECK_STR(out, "cyan");
    settings_set(&s, SettingLed, 0);
    plan = notify_plan(NotifyEvTool, &s);
    notify_plan_summary(&plan, out, sizeof(out));
    CHECK_STR(out, "nothing: it is off");
    plan = notify_plan(NotifyEvDone, &s);
    notify_plan_summary(&plan, out, sizeof(out));
    CHECK_STR(out, "buzz, sound");
    notify_plan_summary(NULL, out, sizeof(out));
    CHECK_STR(out, "nothing: it is off");

    /* every event at every level under every mix of masters fits */
    for(unsigned mask = 0; mask < 16; mask++) {
        for(unsigned ev = 0; ev < NotifyEvCount; ev++) {
            for(unsigned level = 0; level < LevelCount; level++) {
                s = from_mask(mask);
                int i = settings_event_index((NotifyEvent)ev);
                if(i >= 0) settings_set(&s, (unsigned)i, level);
                plan = notify_plan((NotifyEvent)ev, &s);
                memset(out, 'z', sizeof(out));
                size_t n = notify_plan_summary(&plan, out, sizeof(out));
                CHECK(n > 0 && n + 1 < NOTIFY_SUMMARY_LEN && strlen(out) == n);
                CHECK(notify_plan_empty(&plan) == (strcmp(out, "nothing: it is off") == 0));
            }
        }
    }
    /* cut, never past the cap */
    plan = notify_plan(NotifyEvQuestion, NULL);
    for(size_t cap = 1; cap <= sizeof(out); cap++) {
        memset(out, 'z', sizeof(out));
        size_t n = notify_plan_summary(&plan, out, cap);
        CHECK(n < cap && strlen(out) == n);
        memset(out, 'z', sizeof(out));
        n = notify_plan_summary(&NONE, out, cap);
        CHECK(n < cap && strlen(out) == n);
    }
    out[0] = 'z';
    CHECK(notify_plan_summary(&plan, out, 0) == 0 && out[0] == 'z');
    CHECK(notify_plan_summary(&plan, NULL, 8) == 0);
}

/* Files written by earlier versions of the app still load: the keys they have apply, the keys
 * they lack take the defaults, and keys that no longer exist are skipped. */
static void test_backward_compat(void) {
    BridgeSettings s, d;
    settings_defaults(&d);

    /* the first format: five toggles */
    CHECK(parse("sound=1\nvibro=0\nled=1\nwake=1\nquiet_buzz=1\n", &s) == 4);
    CHECK(!s.vibro && s.sound && s.led && s.wake);
    settings_set(&s, SettingVibro, 1);
    CHECK(settings_equal(&s, &d));

    /* 17 rows: before the reminder keys and before open_on / banner */
    static const char* const old17 = "# Agent Bridge settings\n"
                                     "sound=on\nvibro=on\nled=off\nwake=on\n"
                                     "sort=active\nlink_lost=stay\n"
                                     "ev_question=all\nev_done=light+buzz\nev_failed=all\n"
                                     "ev_attention=light+buzz\nev_update=light+buzz\nev_tool=off\n"
                                     "ev_task=light\nev_subagent=light\nev_subagent_done=light\n"
                                     "ev_session=light\nev_link_lost=light\n";
    CHECK(parse(old17, &s) == 17);
    CHECK(!s.led && settings_get(&s, SettingSort) == SortActive);
    CHECK(settings_get(&s, SettingLinkLost) == LinkLostStay);
    CHECK(settings_level(&s, NotifyEvDone) == LevelLightBuzz);
    CHECK(settings_level(&s, NotifyEvTool) == LevelOff);
    CHECK(settings_level(&s, NotifyEvSubagent) == LevelLight);
    CHECK(settings_get(&s, SettingOpenOn) == settings_get(&d, SettingOpenOn));
    CHECK(settings_get(&s, SettingBanner) == settings_get(&d, SettingBanner));
    for(unsigned i = SettingRemindEvery; i < SETTINGS_COUNT; i++)
        CHECK(settings_get(&s, i) == settings_get(&d, i));
    CHECK(settings_profile(&s) == ProfileCustom); /* an old mix is just a custom profile */
    CHECK(!settings_nfc(&s) && !settings_ir_remote(&s)); /* no reader starts by itself */

    /* 23 rows: the file as written before the NFC and IR remote rows. Every key applies, the two
     * readers stay off, and the file written back only gains the two keys. */
    static const char* const old23 =
        "# Agent Bridge settings\n"
        "sound=off\nvibro=on\nled=on\nwake=off\n"
        "sort=active\nlink_lost=2m\nopen_on=always\nbanner=all\n"
        "ev_question=all\nev_done=all\nev_failed=all\nev_attention=all\n"
        "ev_update=light+buzz\nev_tool=light\nev_task=light\nev_subagent=all\n"
        "ev_subagent_done=all\nev_session=light\nev_link_lost=light\n"
        "remind_every=5m\nremind_max=5\nremind_light=always\nremind_led=cyan\n";
    CHECK(parse(old23, &s) == 23);
    CHECK(!s.sound && !s.wake && s.vibro && s.led);
    CHECK(settings_get(&s, SettingSort) == SortActive);
    CHECK(settings_get(&s, SettingLinkLost) == LinkLost2m);
    CHECK(settings_get(&s, SettingOpenOn) == OpenAlways);
    CHECK(settings_get(&s, SettingBanner) == BannerAll);
    CHECK(settings_get(&s, SettingRemindEvery) == Remind5m);
    CHECK(settings_get(&s, SettingRemindMax) == RemindMax5);
    CHECK(settings_get(&s, SettingRemindLight) == RemindLightAlways);
    CHECK(settings_get(&s, SettingRemindLed) == NotifyLedCyan);
    CHECK(!s.nfc && !s.ir_remote && !settings_nfc(&s) && !settings_ir_remote(&s));
    {
        char again[SETTINGS_TEXT_MAX];
        size_t n = settings_format(&s, again, sizeof(again));
        CHECK(n == strlen(old23) + strlen("nfc=off\nir_remote=off\nnight=off\nsilent=off\n"));
        CHECK(strstr(again, "banner=all\nnfc=off\nir_remote=off\nnight=off\nsilent=off\nev_question=all\n") != NULL);
        BridgeSettings back;
        CHECK(settings_parse(again, n, &back) == SETTINGS_COUNT && settings_equal(&s, &back));
    }
    /* an app from before the two rows reading a file from after them skips the two keys: here,
     * the same parser with keys it does not know */
    CHECK(parse("nfc2=on\nir_remote_x=on\nsound=off\n", &s) == 1 && !s.nfc && !s.ir_remote);

    /* the current file, plus keys a later version might add: skipped, nothing else disturbed */
    char text[SETTINGS_FILE_MAX];
    snprintf(text, sizeof(text), "%sprofile=loud\nlaunch=on\n", DEFAULT_TEXT);
    CHECK(parse(text, &s) == SETTINGS_COUNT);
    CHECK(settings_equal(&s, &d) && settings_profile(&s) == ProfileNormal);

    /* what the app writes is what it wrote before profiles: the same keys in the same order */
    char out[SETTINGS_TEXT_MAX];
    CHECK(settings_format(&d, out, sizeof(out)) == strlen(DEFAULT_TEXT));
    CHECK_STR(out, DEFAULT_TEXT);
    CHECK(strlen(DEFAULT_TEXT) < SETTINGS_TEXT_MAX && SETTINGS_TEXT_MAX <= SETTINGS_FILE_MAX);
}

static void test_policy_rows(void) {
    CHECK(sizeof(rows) / sizeof(rows[0]) == NotifyEvCount);
    BridgeSettings all = from_mask(15);
    for(unsigned ev = NOTIFY_EV_FIRST; ev <= NOTIFY_EV_LAST; ev++) {
        settings_set(&all, (unsigned)settings_event_index((NotifyEvent)ev), LevelAll);
    }
    for(size_t r = 0; r < NotifyEvCount; r++) {
        CHECK(rows[r].ev == (NotifyEvent)r);
        NotifyPlan got = notify_plan(rows[r].ev, &all);
        if(settings_event_index(rows[r].ev) >= 0) {
            CHECK(plan_eq(got, rows[r].most)); /* level all, masters on: the whole row */
        } else {
            CHECK(plan_eq(got, NONE)); /* none and quiet never do anything */
        }
        BridgeSettings d;
        settings_defaults(&d);
        CHECK(settings_level(&d, rows[r].ev) == rows[r].level);
    }

    /* every event under every level and every combination of masters */
    for(unsigned mask = 0; mask < 16; mask++) {
        for(unsigned level = 0; level < LevelCount; level++) {
            BridgeSettings s = from_mask(mask);
            for(unsigned ev = NOTIFY_EV_FIRST; ev <= NOTIFY_EV_LAST; ev++) {
                settings_set(&s, (unsigned)settings_event_index((NotifyEvent)ev), level);
            }
            for(size_t r = 0; r < NotifyEvCount; r++) {
                NotifyPlan got = notify_plan(rows[r].ev, &s);
                NotifyLevel lv = settings_event_index(rows[r].ev) >= 0 ? (NotifyLevel)level :
                                                                         LevelOff;
                CHECK(plan_eq(got, expect(rows[r].most, lv, &s)));
                /* the promises in words */
                if(!s.sound) CHECK(got.sound == NotifySoundNone);
                if(!s.vibro) CHECK(got.vibro == NotifyVibroNone);
                if(!s.led) CHECK(got.led == NotifyLedNone && got.blink == NotifyBlinkNone);
                if(!s.wake) CHECK(!got.wake);
                if(got.wake)
                    CHECK(rows[r].ev == NotifyEvQuestion); /* only a question wakes the screen */
                if(level == LevelOff) CHECK(notify_plan_empty(&got));
                if(level == LevelLight)
                    CHECK(got.vibro == NotifyVibroNone && got.sound == NotifySoundNone);
                if(level == LevelBuzz)
                    CHECK(got.led == NotifyLedNone && got.sound == NotifySoundNone);
                if(level != LevelAll) CHECK(got.sound == NotifySoundNone && !got.wake);
                if(got.led != NotifyLedNone) CHECK(got.blink != NotifyBlinkNone);
            }
        }
    }

    /* the defaults: a tool call does nothing; NULL settings read as the defaults */
    BridgeSettings d;
    settings_defaults(&d);
    NotifyPlan tool = notify_plan(NotifyEvTool, &d);
    CHECK(notify_plan_empty(&tool));
    CHECK(tool.vibro == NotifyVibroNone && tool.sound == NotifySoundNone && !tool.wake);
    NotifyPlan q = notify_plan(NotifyEvQuiet, &d);
    CHECK(notify_plan_empty(&q));
    for(size_t r = 0; r < NotifyEvCount; r++) {
        CHECK(plan_eq(notify_plan(rows[r].ev, NULL), notify_plan(rows[r].ev, &d)));
    }

    /* events out of range give nothing */
    NotifyPlan p = notify_plan(NotifyEvCount, &all);
    CHECK(notify_plan_empty(&p));
    p = notify_plan((NotifyEvent)200, &all);
    CHECK(notify_plan_empty(&p));
    p = notify_plan((NotifyEvent)-1, &all);
    CHECK(notify_plan_empty(&p));
    CHECK(notify_plan_empty(NULL));
}

static void test_event_for(void) {
    const State states[] = {StateIdle, StateRunning, StateAsk, StateDone, StateFailed};
    const NotifyEvent loud[] = {
        NotifyEvAttention, NotifyEvUpdate, NotifyEvQuestion, NotifyEvDone, NotifyEvFailed};
    for(size_t i = 0; i < sizeof(states) / sizeof(states[0]); i++) {
        CHECK(notify_event_for(states[i], false, false, MsgEvNone) == loud[i]);
        CHECK(
            notify_event_for(states[i], true, false, MsgEvNone) ==
            NotifyEvQuiet); /* quiet: no event by state */
        CHECK(
            notify_event_for(states[i], false, true, MsgEvNone) ==
            NotifyEvQuestion); /* asking wins */
        CHECK(notify_event_for(states[i], true, true, MsgEvTool) == NotifyEvQuestion);
        /* the ev key names the event, quiet or not */
        CHECK(notify_event_for(states[i], true, false, MsgEvTool) == NotifyEvTool);
        CHECK(notify_event_for(states[i], false, false, MsgEvTask) == NotifyEvTask);
        CHECK(notify_event_for(states[i], true, false, MsgEvSubagent) == NotifyEvSubagent);
        CHECK(notify_event_for(states[i], true, false, MsgEvSubagentDone) == NotifyEvSubagentDone);
        CHECK(notify_event_for(states[i], true, false, MsgEvSession) == NotifyEvSession);
        CHECK(
            notify_event_for(states[i], false, false, (MsgEv)99) ==
            loud[i]); /* unknown kind: by state */
    }
    CHECK(
        notify_event_for((State)77, false, false, MsgEvNone) ==
        NotifyEvAttention); /* unknown state: idle */
}

static void test_names_and_describe(void) {
    CHECK_STR(notify_event_name(NotifyEvQuestion), "question");
    CHECK_STR(notify_event_name(NotifyEvTool), "tool");
    CHECK_STR(notify_event_name(NotifyEvSubagentDone), "subagent_done");
    CHECK_STR(notify_event_name(NotifyEvLinkLost), "link-lost");
    CHECK_STR(notify_event_name(NotifyEvQuiet), "quiet");
    CHECK_STR(notify_event_name(NotifyEvCount), "?");
    CHECK_STR(notify_led_name(NotifyLedYellow), "yellow");
    CHECK_STR(notify_led_name(NotifyLedWhite), "white");
    CHECK_STR(notify_led_name(NotifyLedCount), "?");
    CHECK_STR(notify_blink_name(NotifyBlinkLong), "long");
    CHECK_STR(notify_blink_name(NotifyBlinkCount), "?");
    CHECK_STR(notify_vibro_name(NotifyVibroLong), "long");
    CHECK_STR(notify_vibro_name((NotifyVibro)99), "?");
    CHECK_STR(notify_sound_name(NotifySoundError), "error");
    CHECK_STR(notify_sound_name(NotifySoundTick), "tick");
    CHECK_STR(notify_sound_name((NotifySound)-1), "?");
    for(int i = 0; i < NotifyEvCount; i++)
        CHECK(strcmp(notify_event_name((NotifyEvent)i), "?") != 0);
    for(int i = 0; i < NotifyLedCount; i++)
        CHECK(strcmp(notify_led_name((NotifyLed)i), "?") != 0);
    for(int i = 0; i < NotifyBlinkCount; i++)
        CHECK(strcmp(notify_blink_name((NotifyBlink)i), "?") != 0);
    for(int i = 0; i < NotifyVibroCount; i++)
        CHECK(strcmp(notify_vibro_name((NotifyVibro)i), "?") != 0);
    for(int i = 0; i < NotifySoundCount; i++)
        CHECK(strcmp(notify_sound_name((NotifySound)i), "?") != 0);

    char out[NOTIFY_DESC_LEN];
    BridgeSettings d;
    settings_defaults(&d);
    NotifyPlan p = notify_plan(NotifyEvDone, &d);
    size_t n = notify_plan_describe(NotifyEvDone, &p, out, sizeof(out));
    CHECK_STR(out, "ev=done led=green:short vibro=single sound=success wake=0");
    CHECK(n == strlen(out));
    p = notify_plan(NotifyEvQuestion, &d);
    notify_plan_describe(NotifyEvQuestion, &p, out, sizeof(out));
    CHECK_STR(out, "ev=question led=magenta:double vibro=double sound=chime wake=1");
    p = notify_plan(NotifyEvTool, &d);
    notify_plan_describe(NotifyEvTool, &p, out, sizeof(out));
    CHECK_STR(out, "ev=tool led=none:none vibro=none sound=none wake=0");
    notify_plan_describe(NotifyEvFailed, NULL, out, sizeof(out));
    CHECK_STR(out, "ev=failed led=none:none vibro=none sound=none wake=0");

    /* the longest line fits; any cap cuts and terminates */
    NotifyPlan widest = {
        NotifyLedMagenta, NotifyBlinkDouble, NotifyVibroDouble, NotifySoundSuccess, true};
    n = notify_plan_describe(NotifyEvSubagentDone, &widest, out, sizeof(out));
    CHECK(n < NOTIFY_DESC_LEN - 1);
    CHECK_STR(out, "ev=subagent_done led=magenta:double vibro=double sound=success wake=1");
    for(size_t cap = 1; cap <= sizeof(out); cap++) {
        memset(out, 'z', sizeof(out));
        n = notify_plan_describe(NotifyEvSubagentDone, &widest, out, cap);
        CHECK(n < cap);
        CHECK(strlen(out) == n);
    }
    CHECK(notify_plan_describe(NotifyEvDone, &p, NULL, 10) == 0);
    memset(out, 'z', sizeof(out));
    CHECK(notify_plan_describe(NotifyEvDone, &p, out, 0) == 0);
    CHECK(out[0] == 'z');
    /* values out of range print "?" and stay bounded */
    NotifyPlan wild = {(NotifyLed)99, (NotifyBlink)99, (NotifyVibro)99, (NotifySound)99, true};
    notify_plan_describe((NotifyEvent)99, &wild, out, sizeof(out));
    CHECK_STR(out, "ev=? led=?:? vibro=? sound=? wake=1");
}

/* ---------- fuzz --------------------------------------------------------------------- */

static void test_night_setting(void) {
    BridgeSettings s;
    settings_defaults(&s);
    CHECK(!s.night && settings_get(&s, SettingNight) == 0);
    NotifyPlan loud = notify_plan(NotifyEvDone, &s);
    CHECK(loud.sound != NotifySoundNone && loud.led != NotifyLedNone && loud.vibro != NotifyVibroNone);
    CHECK(parse("night=on\n", &s) == 1 && s.night);
    NotifyPlan quiet = notify_plan(NotifyEvDone, &s);
    CHECK(quiet.sound == NotifySoundNone); /* no sound for any event */
    CHECK(quiet.led == loud.led && quiet.vibro == loud.vibro); /* light and buzz stay */
    for(int ev = NOTIFY_EV_FIRST; ev <= NOTIFY_EV_LAST; ev++)
        CHECK(notify_plan((NotifyEvent)ev, &s).sound == NotifySoundNone);
    char out[SETTINGS_TEXT_MAX];
    size_t n = settings_format(&s, out, sizeof(out));
    CHECK(strstr(out, "night=on\n") != NULL);
    BridgeSettings back;
    CHECK(settings_parse(out, n, &back) == SETTINGS_COUNT && back.night);
    settings_apply_profile(&s, ProfileLoud);
    CHECK(s.night); /* a profile does not touch night mode */
}

/* Silence: one switch, no sound and no buzz for any event and for the question reminder; the LED
 * and the backlight are as the profile says. Saved, not part of a profile, not in a group. */
static void test_silent_setting(void) {
    BridgeSettings s;
    settings_defaults(&s);
    CHECK(!s.silent && settings_get(&s, SettingSilent) == 0);
    NotifyPlan loud = notify_plan(NotifyEvQuestion, &s);
    CHECK(loud.sound != NotifySoundNone && loud.vibro != NotifyVibroNone && loud.wake);
    CHECK(parse("silent=on\n", &s) == 1 && s.silent);
    NotifyPlan quiet = notify_plan(NotifyEvQuestion, &s);
    CHECK(quiet.sound == NotifySoundNone && quiet.vibro == NotifyVibroNone);
    CHECK(quiet.led == loud.led && quiet.blink == loud.blink && quiet.wake == loud.wake);
    for(unsigned p = 0; p < ProfileCount; p++) { /* whatever the profile says */
        settings_apply_profile(&s, (Profile)p);
        CHECK(s.silent);
        for(int ev = NOTIFY_EV_FIRST; ev <= NOTIFY_EV_LAST; ev++) {
            NotifyPlan plan = notify_plan((NotifyEvent)ev, &s);
            CHECK(plan.sound == NotifySoundNone && plan.vibro == NotifyVibroNone);
        }
    }
    settings_apply_profile(&s, ProfileNormal);
    CHECK(settings_profile(&s) == ProfileNormal); /* the profile's name does not change */
    char out[SETTINGS_TEXT_MAX];
    size_t n = settings_format(&s, out, sizeof(out));
    CHECK(strstr(out, "silent=on\n") != NULL);
    BridgeSettings back;
    CHECK(settings_parse(out, n, &back) == SETTINGS_COUNT && back.silent);
    settings_next(&s, SettingSilent);
    CHECK(!s.silent && notify_plan(NotifyEvQuestion, &s).vibro == loud.vibro);
    /* a row of the first page only: no group holds it */
    for(unsigned g = 0; g < GroupCount; g++) {
        unsigned first = settings_group_first(g);
        CHECK(SettingSilent < first || SettingSilent >= first + settings_group_count(g));
    }
}

static void test_fuzz(void) {
    srand(606);
    char buf[600];
    char out[SETTINGS_TEXT_MAX];
    char desc[NOTIFY_DESC_LEN];
    const char* pieces[] = {"sound",   "vibro",      "led",       "wake",
                            "sort",    "link_lost",  "ev_",       "question",
                            "done",    "failed",     "attention", "update",
                            "tool",    "task",       "subagent",  "subagent_done",
                            "session", "link_lost",  "=",         "\n",
                            "\r\n",    " ",          "\t",        "#",
                            ";",       "on",         "off",       "1",
                            "0",       "true",       "no",        "YES",
                            "Off",     "newest",     "active",    "10s",
                            "30s",     "2m",         "stay",      "light",
                            "buzz",    "light+buzz", "all",       "remind_",
                            "every",   "max",        "led",       "1m",
                            "5m",      "always",     "magenta",   "cyan",
                            "none",    "3",          "5",         "\0",
                            "\xff"};
    const size_t n_pieces = sizeof(pieces) / sizeof(pieces[0]);
    for(int round = 0; round < 30000; round++) {
        size_t len = (size_t)(rand() % (int)sizeof(buf));
        for(size_t i = 0; i < len; i++) {
            if(rand() % 3) {
                size_t k = (size_t)rand() % n_pieces;
                size_t kl = pieces[k][0] ? strlen(pieces[k]) : 1; /* "\0" is one byte */
                if(i + kl <= len) {
                    memcpy(buf + i, pieces[k], kl);
                    i += kl - 1;
                    continue;
                }
            }
            buf[i] = (char)(rand() % 256);
        }
        BridgeSettings s;
        unsigned applied = settings_parse(buf, len, &s);
        CHECK(applied <= len / 3 + 1); /* a line that applies is at least "led=0", 5 bytes */
        CHECK(s.sort < SortCount && s.link_lost < LinkLostCount);
        for(unsigned i = 0; i < NOTIFY_EV_SETTINGS; i++)
            CHECK(s.level[i] < LevelCount);
        CHECK(s.remind_every < RemindEveryCount && s.remind_max < RemindMaxCount);
        CHECK(s.remind_light < RemindLightCount && s.remind_led < NotifyLedCount);
        CHECK(remind_led(&s) != NotifyLedNone && remind_max_count(&s) >= 1);
        CHECK(settings_link_lost_seconds(&s) == 0 || settings_link_lost_seconds(&s) >= 10);

        /* whatever came in, what goes out parses back to the same settings */
        size_t n = settings_format(&s, out, sizeof(out));
        CHECK(n > 0 && n < sizeof(out));
        BridgeSettings back;
        CHECK(settings_parse(out, n, &back) == SETTINGS_COUNT);
        CHECK(settings_equal(&s, &back));

        /* a cut read never applies a line it did not get whole */
        size_t cut = (size_t)rand() % (len + 1);
        size_t whole = settings_whole_lines(buf, cut);
        CHECK(whole <= cut);
        CHECK(whole == 0 || buf[whole - 1] == '\n');
        BridgeSettings part;
        settings_parse(buf, whole, &part);

        /* policy: random events and settings stay in range and respect the masters and levels */
        NotifyEvent ev = (NotifyEvent)(rand() % (NotifyEvCount + 3));
        NotifyPlan p = notify_plan(ev, &s);
        CHECK((unsigned)p.led < NotifyLedCount);
        CHECK((unsigned)p.blink < NotifyBlinkCount);
        CHECK((unsigned)p.vibro < NotifyVibroCount);
        CHECK((unsigned)p.sound < NotifySoundCount);
        if(!s.led) CHECK(p.led == NotifyLedNone);
        if(!s.vibro) CHECK(p.vibro == NotifyVibroNone);
        if(!s.sound) CHECK(p.sound == NotifySoundNone);
        if(!s.wake) CHECK(!p.wake);
        if((unsigned)ev >= NotifyEvCount || settings_event_index(ev) < 0)
            CHECK(notify_plan_empty(&p));
        if(settings_level(&s, ev) == LevelOff) CHECK(notify_plan_empty(&p));
        if(settings_level(&s, ev) != LevelAll) CHECK(p.sound == NotifySoundNone && !p.wake);
        size_t cap = 1 + (size_t)(rand() % (int)sizeof(desc));
        size_t d = notify_plan_describe(ev, &p, desc, cap);
        CHECK(d < cap);
        CHECK(strlen(desc) == d);
    }
}

int main(void) {
    struct {
        const char* name;
        void (*fn)(void);
    } tests[] = {
        {"defaults", test_defaults},
        {"accessors", test_accessors},
        {"parse_values", test_parse_values},
        {"choices", test_choices},
        {"parse_corrupt", test_parse_corrupt},
        {"whole_lines", test_whole_lines},
        {"round_trip", test_round_trip},
        {"format_caps", test_format_caps},
        {"profiles", test_profiles},
        {"summaries", test_summaries},
        {"descriptions", test_descriptions},
        {"actions", test_actions},
        {"plan_summary", test_plan_summary},
        {"backward_compat", test_backward_compat},
        {"policy_rows", test_policy_rows},
        {"event_for", test_event_for},
        {"names_and_describe", test_names_and_describe},
        {"night_setting", test_night_setting},
        {"silent_setting", test_silent_setting},
        {"fuzz", test_fuzz},
    };
    for(size_t i = 0; i < sizeof(tests) / sizeof(tests[0]); i++) {
        int before = failures;
        tests[i].fn();
        printf("%-22s %s\n", tests[i].name, failures == before ? "ok" : "FAILED");
    }
    printf(
        "%d tests, %d checks, %d failures\n",
        (int)(sizeof(tests) / sizeof(tests[0])),
        checks,
        failures);
    return failures ? 1 : 0;
}
