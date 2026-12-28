/*
 * Read-only carrier APN probe for AERA recovery.
 * Reads Android's siminfo table plus the default-data-SIM setting. It prints
 * only three APN keys; it does not print IMSI, ICCID, phone numbers or EIDs.
 */
#include <dlfcn.h>
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>

#ifndef AERA_TELEPHONY_DB
#define AERA_TELEPHONY_DB "/data/user_de/0/com.android.providers.telephony/databases/telephony.db"
#endif
#ifndef AERA_SETTINGS_XML
#define AERA_SETTINGS_XML "/data/system/users/0/settings_global.xml"
#endif
#ifndef AERA_PREFERRED_XML
#define AERA_PREFERRED_XML "/data/user_de/0/com.android.providers.telephony/shared_prefs/preferred-full-apn.xml"
#endif
#ifndef AERA_SQLITE_LIB
#define AERA_SQLITE_LIB "libsqlite.so"
#endif

typedef struct sqlite3 sqlite3;
typedef int (*sqlite3_open_v2_fn)(const char *, sqlite3 **, int, const char *);
typedef int (*sqlite3_exec_fn)(sqlite3 *, const char *,
                               int (*)(void *, int, char **, char **), void *,
                               char **);
typedef int (*sqlite3_close_fn)(sqlite3 *);

struct sim_info {
    int id;
    int slot;
    int sim_id;
    char mcc[16];
    char mnc[16];
    char carrier[192];
    char display[192];
};

static struct sim_info SIMS[8];
static int SIM_COUNT;

static void copy_value(char *to, size_t cap, const char *from) {
    if (cap == 0) return;
    if (!from) {
        to[0] = '\0';
        return;
    }
    snprintf(to, cap, "%s", from);
}

static int sim_callback(void *ctx, int count, char **values, char **names) {
    (void)ctx;
    (void)names;
    if (count < 2 || SIM_COUNT >= (int)(sizeof(SIMS) / sizeof(SIMS[0]))) return 0;
    int sim_id = values[1] ? atoi(values[1]) : -1;
    const char *display = count > 5 ? values[5] : NULL;
    int slot = sim_id;
    if (slot < 0 || slot > 1) {
        /* During early recovery boot Android may not have activated the
           siminfo rows yet (sim_id=-1). Infer the physical slot from the
           display name suffix ("...1"/"...2") but keep sim_id so active
           rows always win over inactive ones. */
        if (display) {
            size_t n = strlen(display);
            while (n > 0 && isspace((unsigned char)display[n - 1])) --n;
            if (n > 0 && (display[n - 1] == '1' || display[n - 1] == '2'))
                slot = display[n - 1] - '1';
        }
    }
    if (slot < 0 || slot > 1) return 0;
    struct sim_info *s = &SIMS[SIM_COUNT++];
    s->id = values[0] ? atoi(values[0]) : -1;
    s->slot = slot;
    s->sim_id = sim_id;
    copy_value(s->mcc, sizeof(s->mcc), count > 2 ? values[2] : NULL);
    copy_value(s->mnc, sizeof(s->mnc), count > 3 ? values[3] : NULL);
    copy_value(s->carrier, sizeof(s->carrier), count > 4 ? values[4] : NULL);
    copy_value(s->display, sizeof(s->display), count > 5 ? values[5] : NULL);
    return 0;
}

static int open_telephony_db(sqlite3 **out, sqlite3_close_fn *close_fn,
                             void **lib_out) {
    *out = NULL;
    *close_fn = NULL;
    *lib_out = NULL;
    void *lib = dlopen(AERA_SQLITE_LIB, RTLD_NOW | RTLD_LOCAL);
    if (!lib) {
        fprintf(stderr, "AERA-mobile-apn: libsqlite.so unavailable: %s\n", dlerror());
        return 1;
    }
    sqlite3_open_v2_fn open_v2 = (sqlite3_open_v2_fn)dlsym(lib, "sqlite3_open_v2");
    sqlite3_exec_fn exec = (sqlite3_exec_fn)dlsym(lib, "sqlite3_exec");
    sqlite3_close_fn close_fn_local = (sqlite3_close_fn)dlsym(lib, "sqlite3_close");
    if (!open_v2 || !exec || !close_fn_local) {
        fprintf(stderr, "AERA-mobile-apn: sqlite symbols unavailable\n");
        dlclose(lib);
        return 1;
    }
    char uri[512];
    snprintf(uri, sizeof(uri), "file:%s?mode=ro&immutable=1", AERA_TELEPHONY_DB);
    sqlite3 *db = NULL;
    /* SQLITE_OPEN_READONLY | SQLITE_OPEN_URI */
    if (open_v2(uri, &db, 0x41, NULL) != 0 || !db) {
        fprintf(stderr, "AERA-mobile-apn: cannot open telephony database\n");
        if (db) close_fn_local(db);
        dlclose(lib);
        return 1;
    }
    /* A newer schema has mcc/mnc/carrier_name. Fall back to the minimal query
       if a vendor database lacks those columns. */
    int rc = exec(db,
        "SELECT _id,sim_id,mcc,mnc,carrier_name,display_name FROM siminfo",
        sim_callback, NULL, NULL);
    if (rc != 0) {
        SIM_COUNT = 0;
        rc = exec(db, "SELECT _id,sim_id,mcc,mnc,carrier_name FROM siminfo",
                  sim_callback, NULL, NULL);
    }
    if (rc != 0) {
        SIM_COUNT = 0;
        rc = exec(db, "SELECT _id,sim_id FROM siminfo",
                  sim_callback, NULL, NULL);
    }
    if (rc != 0) {
        fprintf(stderr, "AERA-mobile-apn: siminfo query failed\n");
        close_fn_local(db);
        dlclose(lib);
        return 1;
    }
    *out = db;
    *close_fn = close_fn_local;
    *lib_out = lib;
    return 0;
}

static int attr_value(const char *tag, const char *end, const char *key,
                      char *out, size_t cap) {
    char needle[64];
    snprintf(needle, sizeof(needle), "%s=\"", key);
    const char *p = tag;
    while (p < end) {
        p = strstr(p, needle);
        if (!p || p >= end) return 0;
        p += strlen(needle);
        const char *q = memchr(p, '"', (size_t)(end - p));
        if (!q) return 0;
        size_t n = (size_t)(q - p);
        if (n >= cap) n = cap - 1;
        memcpy(out, p, n);
        out[n] = '\0';
        return 1;
    }
    return 0;
}

static int default_subscription_id(void) {
    FILE *f = fopen(AERA_SETTINGS_XML, "rb");
    if (!f) return -1;
    char *buf = (char *)malloc(2 * 1024 * 1024 + 1);
    if (!buf) {
        fclose(f);
        return -1;
    }
    size_t n = fread(buf, 1, 2 * 1024 * 1024, f);
    fclose(f);
    buf[n] = '\0';
    int result = -1;
    const char *p = buf;
    while ((p = strstr(p, "<setting")) != NULL) {
        const char *end = strchr(p, '>');
        if (!end) break;
        char name[128] = {0}, value[128] = {0};
        if (attr_value(p, end, "name", name, sizeof(name)) &&
            strcmp(name, "multi_sim_data_call") == 0 &&
            attr_value(p, end, "value", value, sizeof(value))) {
            char *ep = NULL;
            long v = strtol(value, &ep, 10);
            if (ep != value && v >= 0 && v <= 1000000) result = (int)v;
            break;
        }
        p = end + 1;
    }
    free(buf);
    return result;
}

static const char *apn_for(const struct sim_info *s) {
    char name[192];
    snprintf(name, sizeof(name), "%s", s->carrier);
    for (char *p = name; *p; ++p) *p = (char)tolower((unsigned char)*p);
    if (strstr(name, "unicom") || strstr(name, "联通")) return "3gnet";
    if (strstr(name, "telecom") || strstr(name, "电信")) return "ctnet";
    if (strstr(name, "mobile") || strstr(name, "移动")) return "cmnet";
    if (strstr(name, "broadnet") || strstr(name, "广电")) return "cbnet";
    char mcc[16], mnc[16];
    snprintf(mcc, sizeof(mcc), "%s", s->mcc);
    snprintf(mnc, sizeof(mnc), "%s", s->mnc);
    if (strcmp(mcc, "460") == 0) {
        int n = atoi(mnc);
        if (n == 0 || n == 2 || n == 4 || n == 7 || n == 8) return "cmnet";
        if (n == 1 || n == 6 || n == 9) return "3gnet";
        if (n == 3 || n == 5 || n == 11) return "ctnet";
        if (n == 15 || n == 17) return "cbnet";
    }
    return "";
}

/* Last-resort fallback: Android's preferred-full-apn.xml already carries
   the user's chosen APN keyed by siminfo._id. Only used if the carrier
   name/MCC/MNC table above could not identify an APN. */
static int preferred_apn(int id, char *out, size_t cap) {
    if (id < 0 || cap == 0) return 0;
    FILE *f = fopen(AERA_PREFERRED_XML, "rb");
    if (!f) return 0;
    size_t limit = 1024 * 1024;
    char *buf = (char *)malloc(limit + 1);
    if (!buf) {
        fclose(f);
        return 0;
    }
    size_t n = fread(buf, 1, limit, f);
    fclose(f);
    buf[n] = '\0';
    char needle[48];
    snprintf(needle, sizeof(needle), "name=\"apn%d\"", id);
    int ok = 0;
    char *p = strstr(buf, needle);
    if (p) {
        p = strchr(p + strlen(needle), '>');
        if (p) {
            ++p;
            char *q = strchr(p, '<');
            if (q) {
                while (p < q && isspace((unsigned char)*p)) ++p;
                while (q > p && isspace((unsigned char)q[-1])) --q;
                size_t len = (size_t)(q - p);
                if (len > 0 && len < cap) {
                    ok = 1;
                    for (size_t i = 0; i < len; ++i) {
                        unsigned char c = (unsigned char)p[i];
                        if (c <= 0x20 || c >= 0x7f) {
                            ok = 0;
                            break;
                        }
                    }
                }
                if (ok) {
                    memcpy(out, p, len);
                    out[len] = '\0';
                }
            }
        }
    }
    free(buf);
    return ok;
}

int main(void) {
    sqlite3 *db = NULL;
    sqlite3_close_fn close_fn = NULL;
    void *lib = NULL;
    int rc = open_telephony_db(&db, &close_fn, &lib);
    if (rc != 0) return rc;
    int default_id = default_subscription_id();
    char slot0[64] = "";
    char slot1[64] = "";
    int score0 = -1;
    int score1 = -1;
    int default_slot = -1;
    for (int i = 0; i < SIM_COUNT; ++i) {
        char apn[64] = "";
        const char *mapped = apn_for(&SIMS[i]);
        if (mapped && *mapped) {
            snprintf(apn, sizeof(apn), "%s", mapped);
        } else {
            preferred_apn(SIMS[i].id, apn, sizeof(apn));
        }
        int score = SIMS[i].sim_id >= 0 ? 2 : 1;
        if (SIMS[i].slot == 0 && *apn && score > score0) {
            snprintf(slot0, sizeof(slot0), "%s", apn);
            score0 = score;
        }
        if (SIMS[i].slot == 1 && *apn && score > score1) {
            snprintf(slot1, sizeof(slot1), "%s", apn);
            score1 = score;
        }
        if (SIMS[i].id == default_id) default_slot = SIMS[i].slot;
    }
    if (default_slot < 0 && SIM_COUNT == 1) default_slot = SIMS[0].slot;
    if (default_slot < 0 && SIM_COUNT > 0)
        default_slot = (score0 < 0 && score1 >= 0) ? 1 : 0;
    const char *slot_default = default_slot == 1 ? slot1 : slot0;
    printf("apn0=%s\napn1=%s\napn2=%s\n", slot_default, slot0, slot1);
    fflush(stdout);
    close_fn(db);
    dlclose(lib);
    return 0;
}
