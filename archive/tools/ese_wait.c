#define _GNU_SOURCE

#include <dlfcn.h>
#include <fcntl.h>
#include <link.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/system_properties.h>
#include <time.h>
#include <unistd.h>

/*
 * Keep the recovery's original /data wait and FBE retry loop unchanged.
 * Only the two usleep(2000) calls immediately after failed Decrypt_DE
 * attempts in /system/bin/recovery are replaced by a wait for eSE
 * readiness.  Other usleep callers in recovery and all children are
 * left alone.
 */
static uintptr_t main_base;
static int (*next_usleep)(useconds_t);
static int (*next_mount)(const char *, const char *, const char *,
                         unsigned long, const void *);
static int data_wait_complete;

static void log_line(const char *line)
{
    int fd = open("/tmp/aera-ese-wait.log", O_WRONLY | O_CREAT | O_APPEND, 0644);
    if (fd >= 0) {
        write(fd, line, strlen(line));
        close(fd);
    }
}

static int find_main(struct dl_phdr_info *info, size_t size, void *data)
{
    (void)size;
    (void)data;
    if (info->dlpi_name == NULL || info->dlpi_name[0] == '\0') {
        main_base = (uintptr_t)info->dlpi_addr;
        return 1;
    }
    return 0;
}

static int property_is(const char *name, const char *value)
{
    char current[PROP_VALUE_MAX];
    current[0] = '\0';
    __system_property_get(name, current);
    return strcmp(current, value) == 0;
}

static int wait_for_ese(void)
{
    for (int i = 0; i < 500; ++i) {
        if (property_is("vendor.aera.crypto.consumers_ready", "1") &&
            property_is("init.svc.vendor.secure_element", "running"))
            return 1;
        struct timespec delay = {0, 10 * 1000 * 1000};
        nanosleep(&delay, NULL);
    }
    return 0;
}

__attribute__((constructor)) static void initialize(void)
{
    dl_iterate_phdr(find_main, NULL);
    next_usleep = dlsym(RTLD_NEXT, "usleep");
    next_mount = dlsym(RTLD_NEXT, "mount");
    unsetenv("LD_PRELOAD");
    log_line("aera-ese-wait preload loaded\n");
}

int mount(const char *source, const char *target, const char *filesystemtype,
          unsigned long mountflags, const void *data)
{
    if (next_mount == NULL)
        next_mount = dlsym(RTLD_NEXT, "mount");
    int result = next_mount(source, target, filesystemtype, mountflags, data);

    if (result == 0 && target != NULL && strcmp(target, "/data") == 0 &&
        __atomic_exchange_n(&data_wait_complete, 1, __ATOMIC_ACQ_REL) == 0) {
        log_line("/data mounted: waiting for eSE\n");
        if (wait_for_ese())
            log_line("/data mounted: eSE ready\n");
        else
            log_line("/data mounted: eSE wait timed out\n");
    }
    return result;
}

int usleep(useconds_t usec)
{
    uintptr_t return_address = (uintptr_t)__builtin_return_address(0);

    if (main_base != 0 &&
        (return_address == main_base + 0x5e8c20 ||
         return_address == main_base + 0x5e8c30)) {
        log_line("FBE retry: waiting for eSE\n");
        if (wait_for_ese())
            log_line("FBE retry: eSE ready\n");
        else
            log_line("FBE retry: eSE wait timed out\n");
        return 0;
    }

    if (next_usleep == NULL)
        next_usleep = dlsym(RTLD_NEXT, "usleep");
    if (next_usleep != NULL)
        return next_usleep(usec);

    struct timespec delay = {usec / 1000000,
                             (long)(usec % 1000000) * 1000};
    nanosleep(&delay, NULL);
    return 0;
}
