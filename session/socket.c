// dbus.io's blocking connect, handshake and flush cannot observe a caller's
// cancellation. Keep only the Linux nonblocking syscalls on this side.
#include <errno.h>
#include <poll.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

uint32_t bds_uid(void) { return geteuid(); }

int32_t bds_open(const uint8_t *name, size_t n, _Bool abstract) {
    struct sockaddr_un address = { .sun_family = AF_UNIX };
    if (!n || n >= sizeof address.sun_path) return -1;
    if (!abstract && (name[0] != '/' || memchr(name, 0, n))) return -1;
    memcpy(address.sun_path + abstract, name, n);
    int fd = socket(AF_UNIX, SOCK_STREAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0);
    if (fd < 0) return -1;
    if (connect(fd, (void *)&address, offsetof(struct sockaddr_un, sun_path) + n + 1)) {
        close(fd);
        return -1;
    }
    return fd;
}

void bds_close(int32_t fd) { close(fd); }

static int32_t count(ssize_t n) {
    if (n < 0 && (errno == EINTR || errno == EAGAIN)) return 0;
    return n > 0 ? (int32_t)n : -1;
}

int32_t bds_write(int32_t fd, const uint8_t *data, size_t n) {
    return count(send(fd, data, n, MSG_NOSIGNAL | MSG_DONTWAIT));
}

int32_t bds_read(int32_t fd, uint8_t *data, size_t n) {
    return count(recv(fd, data, n, MSG_DONTWAIT));
}

_Bool bds_wait(int32_t fd, _Bool writing, int32_t ms) {
    struct pollfd p = { .fd = fd, .events = writing ? POLLOUT : POLLIN };
    return poll(&p, 1, ms) >= 0 || errno == EINTR;
}
