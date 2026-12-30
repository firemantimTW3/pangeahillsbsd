/* Tests for the user, pid and net namespaces of FreeBSD's Linux layer, as a program that sandboxes itself uses them.
 * Static Linux program; one line per test. The same program is run on Linux as the reference. */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <linux/capability.h>
#include <netinet/in.h>
#include <sched.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/ptrace.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static int good, bad, skipped, broken;
#define BROKEN 0xffff            /* a wait status that no test asks for */
static void judge(const char *name, int ok, int st) {
	printf("  %s  %s\n", ok ? "GOOD    " : "NOT GOOD", name);
	if (!ok) printf("            (%s %d)\n", WIFEXITED(st) ? "step" : "signal", WIFEXITED(st) ? WEXITSTATUS(st) : WTERMSIG(st));
	fflush(stdout);
	if (ok) good++; else bad++;
}
#define EXITED(st, code) (WIFEXITED(st) && WEXITSTATUS(st) == (code))
static int in_child(int (*fn)(void)) {
	fflush(stdout);
	pid_t pid = fork(), got;
	if (pid == 0) _exit(fn());
	int st = BROKEN;
	if (pid > 0) do got = waitpid(pid, &st, 0); while (got == -1 && errno == EINTR);
	if (pid < 0 || got != pid) { st = BROKEN; broken++; printf("  (the test itself could not be run: %s)\n", strerror(errno)); }
	return st;
}
static pid_t clone_ns(int flags) { return syscall(SYS_clone, flags | SIGCHLD, 0, 0, 0, 0); }
static int put(const char *path, const char *text) {
	int fd = open(path, O_WRONLY);
	if (fd < 0) return -1;
	ssize_t n = write(fd, text, strlen(text));
	close(fd);
	return n == (ssize_t)strlen(text) ? 0 : -1;
}
static int maps(uid_t uid, gid_t gid) {
	char line[64];
	if (access("/proc/self/setgroups", F_OK) == 0 && put("/proc/self/setgroups", "deny")) return -1;
	snprintf(line, sizeof line, "%d %d 1\n", gid, gid); if (put("/proc/self/gid_map", line)) return -2;
	snprintf(line, sizeof line, "%d %d 1\n", uid, uid); if (put("/proc/self/uid_map", line)) return -3;
	return 0;
}
static int caps(unsigned long long *eff) {
	struct __user_cap_header_struct h = { .version = _LINUX_CAPABILITY_VERSION_3 };
	struct __user_cap_data_struct d[2] = {{0}};
	if (syscall(SYS_capget, &h, d)) return -1;
	*eff = d[0].effective | (unsigned long long)d[1].effective << 32;
	return (d[0].permitted | d[1].permitted | d[0].inheritable | d[1].inheritable | d[0].effective | d[1].effective) != 0;
}
static int capset_to(unsigned long long set) {
	struct __user_cap_header_struct h = { .version = _LINUX_CAPABILITY_VERSION_3 };
	struct __user_cap_data_struct d[2] = {{0}};
	d[0].effective = d[0].permitted = (unsigned)set; d[1].effective = d[1].permitted = (unsigned)(set >> 32);
	return syscall(SYS_capset, &h, d);
}
static int nnp(void) { return prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0); }
static int here(void) {          /* FreeBSD's Linux layer, not Linux: it names a process's namespaces in its status */
	char line[256]; int found = 0;
	FILE *f = fopen("/proc/self/status", "r");
	while (f && fgets(line, sizeof line, f)) if (!strncmp(line, "Namespaces:", 11)) found = 1;
	if (f) fclose(f);
	return found;
}
static int said(const char *path, const char *text) {
	char b[32] = ""; int fd = open(path, O_RDONLY);
	if (fd < 0) return 0;
	ssize_t n = read(fd, b, sizeof b - 1); close(fd);
	return n > 0 && !strcmp(b, text);
}
static pid_t outer;              /* the pid, outside, of the process that makes the namespaces */
static char *self;

static int t_files(void) {
	return access("/proc/self/ns/user", F_OK) || access("/proc/self/ns/pid", F_OK) || access("/proc/self/ns/net", F_OK) ? 1 : 0;
}
static int t_user(void) {        /* what Chromium does to find out whether it can use namespaces */
	uid_t uid = getuid(); gid_t gid = getgid(); unsigned long long eff;
	nnp();
	pid_t pid = clone_ns(CLONE_NEWUSER);
	if (pid < 0) return 1;
	if (pid == 0) {
		if (maps(uid, gid)) _exit(2);
		if (getuid() != uid || getgid() != gid) _exit(3);
		if (caps(&eff) != 1 || !(eff >> CAP_SYS_ADMIN & 1) || !(eff >> CAP_SYS_CHROOT & 1)) _exit(4);
		if (capset_to(0)) _exit(5);
		if (caps(&eff) != 0) _exit(6);
		if (capset_to(1ULL << CAP_SYS_ADMIN) != -1 || errno != EPERM) _exit(7);      /* gone is gone */
		if (clone_ns(CLONE_NEWPID) != -1 || errno != EPERM) _exit(8);                 /* and with them what they allowed */
		if (unshare(CLONE_NEWUSER)) _exit(9);                                         /* a new one can always be had */
		if (caps(&eff) != 1) _exit(10);
		_exit(0);
	}
	int st; waitpid(pid, &st, 0);
	return WIFEXITED(st) ? WEXITSTATUS(st) : 99;
}
static int t_foreign_map(void) { /* only one's own id can be mapped, and only onto itself */
	uid_t uid = getuid();
	char line[64];
	nnp();
	if (unshare(CLONE_NEWUSER)) return 1;
	snprintf(line, sizeof line, "%d %d 1\n", uid, uid + 1);
	if (put("/proc/self/uid_map", line) == 0) return 2;
	snprintf(line, sizeof line, "0 0 4294967295\n");
	if (put("/proc/self/uid_map", line) == 0) return 3;
	return 0;
}
static int t_setgroups(void) {   /* "deny" written to setgroups is read back, cannot be taken back, and holds */
	uid_t uid = getuid(); gid_t gid = getgid(); char line[64];
	nnp();
	if (unshare(CLONE_NEWUSER)) return 1;
	if (!said("/proc/self/setgroups", "allow\n")) return 2;
	if (put("/proc/self/setgroups", "deny")) return 3;
	if (!said("/proc/self/setgroups", "deny\n")) return 4;
	if (put("/proc/self/setgroups", "allow") == 0) return 5;
	if (!said("/proc/self/setgroups", "deny\n")) return 6;
	errno = 0; if (!(setgroups(0, NULL) == -1 && errno == EPERM)) return 7;
	snprintf(line, sizeof line, "%d %d 1\n", gid, gid); if (put("/proc/self/gid_map", line)) return 10;
	snprintf(line, sizeof line, "%d %d 1\n", uid, uid); if (put("/proc/self/uid_map", line)) return 11;
	if (unshare(CLONE_NEWUSER)) return 8;                                             /* a namespace made inside keeps it */
	return said("/proc/self/setgroups", "deny\n") ? 0 : 9;
}
static int t_pid(void) {         /* process 1 of a new pid namespace */
	uid_t uid = getuid(); gid_t gid = getgid();
	int p[2], st;
	nnp();
	outer = getpid();
	if (pipe(p)) return 1;
	pid_t pid = clone_ns(CLONE_NEWUSER | CLONE_NEWPID | CLONE_NEWNET);
	if (pid < 0) return 2;
	if (pid == 0) {
		close(p[0]);
		if (getpid() != 1) _exit(3);
		if (getppid() != 0) _exit(4);
		if (syscall(SYS_gettid) != 1) _exit(5);
		if (maps(uid, gid)) _exit(6);
		if (kill(1, 0) || syscall(SYS_tgkill, 1, 1, 0)) _exit(7);                     /* itself, by the number it sees */
		if (kill(outer, 0) != -1 || errno != ESRCH) _exit(8);                         /* its maker is not there for it */
		if (kill(-1, 0) != -1) _exit(9);
		pid_t kid = fork();
		if (kid < 0) _exit(10);
		if (kid == 0) {                                                               /* a second process in the namespace */
			if (getpid() == 1 || getppid() != 1) _exit(1);
			if (kill(1, 0)) _exit(2);                                                 /* can signal process 1 */
			if (kill(outer, 0) != -1 || errno != ESRCH) _exit(3);
			_exit(0);
		}
		if (waitpid(kid, &st, 0) != kid || !EXITED(st, 0)) _exit(11);
		if (fork() == 0) { sleep(30); _exit(0); }                                     /* one that stays behind, holding the pipe */
		_exit(0);                                                                     /* process 1 ends: the one behind must go */
	}
	close(p[1]);
	if (pid == 1) return 12;                                                          /* from outside it has its own number */
	if (waitpid(pid, &st, 0) != pid) return 13;
	if (!WIFEXITED(st)) return 14;
	if (WEXITSTATUS(st)) return 20 + WEXITSTATUS(st);
	char c; alarm(5);
	return read(p[0], &c, 1) == 0 ? 0 : 15;                                           /* the pipe closes at once: it was killed */
}
static int t_one(void) {         /* process 1 is 1 to itself in every call that takes a process id, not only in kill */
	struct rlimit64 { unsigned long long cur, max; } lim;
	struct timespec ts;
	nnp();
	pid_t pid = clone_ns(CLONE_NEWUSER | CLONE_NEWPID);
	if (pid < 0) return 1;
	if (pid == 0) {
		if (getpid() != 1) _exit(2);
		if (syscall(SYS_prlimit64, 1, RLIMIT_NOFILE, NULL, &lim) || lim.cur == 0) _exit(3);
		if (syscall(SYS_ioprio_get, 1 /* a process */, 1) < 0) _exit(4);
		if (clock_gettime((~(clockid_t)1 << 3) | 2 /* the processor time of process 1 */, &ts)) _exit(5);
		if (syscall(SYS_kcmp, 1, 1, 1 /* the same memory? */, 0, 0) != 0) _exit(6);
		if (syscall(SYS_sched_getscheduler, 1) < 0) _exit(7);
		if (getsid(1) < 0) _exit(8);
		_exit(0);
	}
	int st; if (waitpid(pid, &st, 0) != pid) return 9;
	return WIFEXITED(st) ? WEXITSTATUS(st) : 99;
}
static int t_touch(void) {       /* every call that takes a process id and changes or stops something: none reaches outside */
	uid_t uid = getuid(); gid_t gid = getgid();
	nnp();
	outer = getpid();
	pid_t pid = clone_ns(CLONE_NEWUSER | CLONE_NEWPID);
	if (pid < 0) return 1;
	if (pid == 0) {
		if (maps(uid, gid)) _exit(2);
		siginfo_t si = { .si_signo = SIGUSR1, .si_code = SI_QUEUE };
		struct sched_param sp = { 0 }; cpu_set_t cpus; CPU_ZERO(&cpus); CPU_SET(0, &cpus);
		struct rlimit64 { unsigned long long cur, max; } rl = { 1 << 20, 1 << 20 };
		struct iovec { void *base; size_t len; } io = { &si, 1 };
		if (kill(outer, SIGUSR1) != -1) _exit(10);
		if (syscall(SYS_tkill, outer, SIGUSR1) != -1) _exit(11);
		if (syscall(SYS_tgkill, outer, outer, SIGUSR1) != -1) _exit(12);
		if (syscall(SYS_rt_sigqueueinfo, outer, SIGUSR1, &si) != -1) _exit(13);
		if (syscall(SYS_rt_tgsigqueueinfo, outer, outer, SIGUSR1, &si) != -1) _exit(14);
		if (setpgid(outer, 0) != -1) _exit(15);
		if (sched_setscheduler(outer, SCHED_OTHER, &sp) != -1) _exit(16);
		if (sched_setparam(outer, &sp) != -1) _exit(17);
		if (sched_setaffinity(outer, sizeof cpus, &cpus) != -1) _exit(18);
		if (setpriority(PRIO_PROCESS, outer, 19) != -1) _exit(19);
		if (syscall(SYS_prlimit64, outer, RLIMIT_CORE, &rl, NULL) != -1) _exit(20);
		if (ptrace(PTRACE_SEIZE, outer, 0, 0) != -1) _exit(21);
		if (syscall(SYS_process_vm_writev, outer, &io, 1, &io, 1, 0) != -1) _exit(22);
		int sv[2], who = outer;                                                       /* nor is one named to get a file's signals */
		if (socketpair(AF_UNIX, SOCK_STREAM, 0, sv)) _exit(23);
		if (fcntl(sv[0], F_SETOWN, outer) != -1) _exit(24);
		if (ioctl(sv[0], FIOSETOWN, &who) != -1) _exit(25);
		if (ioctl(sv[0], SIOCSPGRP, &who) != -1) _exit(26);
		if (fcntl(sv[0], F_SETOWN, 1) || syscall(SYS_fcntl, sv[0], F_GETOWN) != 1) _exit(27);   /* itself it can name, by the number it sees */
		_exit(0);
	}
	int st; waitpid(pid, &st, 0);
	return WIFEXITED(st) ? WEXITSTATUS(st) : 99;
}
static int t_signal_down(void) { /* from outside, a namespace's processes can be signalled */
	nnp();
	pid_t pid = clone_ns(CLONE_NEWUSER | CLONE_NEWPID);
	if (pid == 0) { pause(); _exit(0); }
	usleep(100000);
	if (kill(pid, SIGKILL)) return 1;                                                 /* (Linux drops other signals to a process 1 that has no handler) */
	int st; waitpid(pid, &st, 0);
	return WIFSIGNALED(st) && WTERMSIG(st) == SIGKILL ? 0 : 2;
}
static int t_net(void) {         /* no network in a new net namespace */
	nnp();
	pid_t pid = clone_ns(CLONE_NEWUSER | CLONE_NEWNET);
	if (pid == 0) {
		int s = socket(AF_INET, SOCK_STREAM, 0), ok = s < 0;
		if (!ok) {
			struct sockaddr_in a = { .sin_family = AF_INET, .sin_port = htons(80) };
			inet_pton(AF_INET, "1.1.1.1", &a.sin_addr);
			struct timeval tv = { 3, 0 }; setsockopt(s, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof tv);
			ok = connect(s, (struct sockaddr *)&a, sizeof a) < 0;
		}
		if (!ok) _exit(1);
		int sv[2];
		_exit(socketpair(AF_UNIX, SOCK_STREAM, 0, sv) ? 2 : 0);                       /* local ones are still to be had */
	}
	int st; waitpid(pid, &st, 0);
	return WIFEXITED(st) ? WEXITSTATUS(st) : 99;
}
static int t_no_caps(void) {     /* without a user namespace: no pid or net namespace */
	nnp();
	if (getuid() == 0) return 0;
	if (clone_ns(CLONE_NEWPID) != -1 || errno != EPERM) return 1;
	if (clone_ns(CLONE_NEWNET) != -1 || errno != EPERM) return 2;
	if (unshare(CLONE_NEWNET) != -1 || errno != EPERM) return 3;
	return 0;
}
static int chroot_helper(void *arg) { if (chroot("/proc/self/fdinfo/") || chdir("/")) _exit(1); _exit(0); }
static int t_chroot(void) {      /* shut oneself into an empty directory, the way Chromium does, and still see one's open files */
	static char stack[65536];
	uid_t uid = getuid(); gid_t gid = getgid();
	nnp();
	int proc = open("/proc", O_DIRECTORY | O_RDONLY | O_CLOEXEC);
	if (proc < 0) return 1;
	if (unshare(CLONE_NEWUSER) || maps(uid, gid)) return 2;
	pid_t pid = clone(chroot_helper, stack + sizeof stack, CLONE_FS | CLONE_VM | CLONE_VFORK | SIGCHLD, NULL);
	int st;
	if (pid < 0 || waitpid(pid, &st, 0) != pid || !EXITED(st, 0)) return 3;
	struct stat sb;
	if (stat("/proc", &sb) == 0 || (stat("/", &sb) == 0 && access("/etc", F_OK) == 0)) return 4;
	if (open("/etc/passwd", O_RDONLY) >= 0) return 5;
	int fds = openat(proc, "self/fd/", O_DIRECTORY | O_RDONLY | O_CLOEXEC);          /* through the /proc opened before */
	if (fds < 0) return 6;
	DIR *d = fdopendir(fds); struct dirent *de; int seen = 0, dirs = 0;
	while ((de = readdir(d))) {
		if (de->d_name[0] == '.') continue;
		if (fstatat(fds, de->d_name, &sb, 0)) return 7;
		seen++; if (S_ISDIR(sb.st_mode)) dirs++;
	}
	if (seen < 5) return 8;                                                           /* 0, 1, 2, proc, fds */
	if (dirs != 2) return 9;                                                          /* exactly the two directories held open */
	if (fstatat(proc, "self/task/", &sb, 0) || sb.st_nlink != 3) return 10;
	return 0;
}
static int t_chroot_plain(void) { /* without a user namespace a program cannot change its root, whatever it has promised */
	if (getuid() == 0) return 0;
	nnp();
	errno = 0;
	return chroot("/tmp") == -1 && errno == EPERM ? 0 : 1;
}
static int t_chroot_once(void) { /* this layer only: a sandbox changes its root once (Linux allows it again) */
	uid_t uid = getuid(); gid_t gid = getgid();
	nnp();
	if (unshare(CLONE_NEWUSER) || maps(uid, gid)) return 1;
	if (chroot("/tmp")) return 2;
	errno = 0;
	return chroot("/") == -1 && errno == EPERM ? 0 : 3;
}
static int t_exec(void) {        /* execve: still process 1, but the capabilities are gone */
	nnp();
	pid_t pid = clone_ns(CLONE_NEWUSER | CLONE_NEWPID);
	if (pid == 0) { execl(self, self, "after-exec", (char *)NULL); _exit(50); }
	int st; waitpid(pid, &st, 0);
	return WIFEXITED(st) ? WEXITSTATUS(st) : 99;
}
static int t_exec_native(void) { /* turning into a FreeBSD program in a namespace ends the process */
	nnp();
	pid_t pid = clone_ns(CLONE_NEWUSER | CLONE_NEWPID);
	if (pid == 0) { execl("/native/true", "true", (char *)NULL); _exit(50); }
	int st; waitpid(pid, &st, 0);
	return WIFSIGNALED(st) && WTERMSIG(st) == SIGKILL ? 0 : 1;
}
static int t_exec_native_one(void) { /* process 1 turning into a FreeBSD program ends, and with it everything in its namespace */
	int p[2], st;
	nnp();
	if (pipe(p)) return 1;
	pid_t pid = clone_ns(CLONE_NEWUSER | CLONE_NEWPID);
	if (pid < 0) return 2;
	if (pid == 0) {
		close(p[0]);
		pid_t kid = fork();
		if (kid < 0) _exit(51);
		if (kid == 0) { sleep(30); _exit(0); }                                        /* one that stays behind, holding the pipe */
		fcntl(p[1], F_SETFD, FD_CLOEXEC);
		execl("/native/true", "true", (char *)NULL); _exit(50);
	}
	close(p[1]);
	if (waitpid(pid, &st, 0) != pid) return 3;
	if (!(WIFSIGNALED(st) && WTERMSIG(st) == SIGKILL)) return 4;
	char c; alarm(5);
	return read(p[0], &c, 1) == 0 ? 0 : 5;                                            /* the pipe closes at once: it was killed */
}
static int t_memfd(void) {       /* memory opened a second time by its number: read-only when asked so */
	char path[64];
	int fd = memfd_create("t", MFD_CLOEXEC);
	if (fd < 0 || ftruncate(fd, 4096) || write(fd, "abc", 3) != 3) return 1;
	snprintf(path, sizeof path, "/proc/self/fd/%d", fd);
	int ro = open(path, O_RDONLY | O_CLOEXEC);
	if (ro < 0) return 2;
	if ((fcntl(ro, F_GETFL) & O_ACCMODE) != O_RDONLY) return 3;
	if ((fcntl(fd, F_GETFL) & O_ACCMODE) != O_RDWR) return 4;
	if (write(ro, "x", 1) != -1) return 5;
	char b[3]; if (pread(ro, b, 3, 0) != 3 || memcmp(b, "abc", 3)) return 6;        /* the same memory */
	if (mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_SHARED, ro, 0) != MAP_FAILED) return 7;
	if (mmap(NULL, 4096, PROT_READ, MAP_SHARED, ro, 0) == MAP_FAILED) return 8;
	if (!(fcntl(ro, F_GETFD) & FD_CLOEXEC)) return 9;
	return 0;
}
static int t_file_anew(void) {   /* a file opened a second time by its number is a new opening of it */
	char path[64], name[] = "/tmp/ns-test-XXXXXX";
	int fd = mkstemp(name);
	if (fd < 0) return 1;
	unlink(name);
	if (write(fd, "abcdef", 6) != 6) return 2;
	snprintf(path, sizeof path, "/proc/self/fd/%d", fd);
	int ro = open(path, O_RDONLY);
	if (ro < 0) return 3;
	if ((fcntl(ro, F_GETFL) & O_ACCMODE) != O_RDONLY) return 4;
	char b[3]; if (read(ro, b, 3) != 3 || memcmp(b, "abc", 3)) return 5;            /* its own place in the file: the start */
	return 0;
}

int main(int argc, char **argv) {
	self = argv[0];
	if (argc > 1 && !strcmp(argv[1], "after-exec")) { unsigned long long eff; return getpid() != 1 ? 1 : caps(&eff) != 0 ? 2 : 0; }
	int st;
	printf("namespaces\n");
	st = in_child(t_files); judge("/proc/self/ns says there are user, pid and net namespaces", EXITED(st, 0), st);
	st = in_child(t_user); judge("a user namespace: its capabilities, giving them up for good, a new one", EXITED(st, 0), st);
	st = in_child(t_foreign_map); judge("only one's own id can be mapped, onto itself", EXITED(st, 0), st);
	st = in_child(t_setgroups); judge("setgroups: \"deny\" is read back, stays, and holds", EXITED(st, 0), st);
	st = in_child(t_no_caps); judge("no pid or net namespace without the capability", EXITED(st, 0), st);
	st = in_child(t_pid); judge("a pid namespace: process 1, what it can signal, and its end takes the rest along", EXITED(st, 0), st);
	st = in_child(t_one); judge("process 1 is 1 to itself in the other calls that take a process id", EXITED(st, 0), st);
	st = in_child(t_touch); judge("no call that takes a process id changes or stops a process outside the namespace", EXITED(st, 0), st);
	st = in_child(t_signal_down); judge("from outside, a process in a namespace can be signalled", EXITED(st, 0), st);
	st = in_child(t_net); judge("a net namespace: no way out, local sockets still", EXITED(st, 0), st);
	st = in_child(t_chroot); judge("shut into an empty directory: no files, and one's open files still listed through the old /proc", EXITED(st, 0), st);
	st = in_child(t_chroot_plain); judge("without a user namespace the root cannot be changed", EXITED(st, 0), st);
	if (here()) { st = in_child(t_chroot_once); judge("a sandbox changes its root once, not again", EXITED(st, 0), st); }
	else { skipped++; printf("  (skipped: a sandbox changes its root once; a check for this layer only)\n"); }
	st = in_child(t_exec); judge("after execve: still process 1, capabilities gone", EXITED(st, 0), st);
	if (access("/native/true", X_OK) == 0) { st = in_child(t_exec_native); judge("execve of a FreeBSD program in a namespace ends the process", EXITED(st, 0), st); }
	else { skipped++; printf("  (skipped: no FreeBSD program at /native/true; a check for this layer only)\n"); }
	if (access("/native/true", X_OK) == 0) { st = in_child(t_exec_native_one); judge("process 1 turning into a FreeBSD program takes its namespace along", EXITED(st, 0), st); }
	else { skipped++; printf("  (skipped: no FreeBSD program at /native/true; a check for this layer only)\n"); }
	st = in_child(t_memfd); judge("memory opened again by its number is read-only when asked for so", EXITED(st, 0), st);
	st = in_child(t_file_anew); judge("a file opened again by its number is opened anew", EXITED(st, 0), st);
	printf("\n%d good, %d not good, %d skipped.\n", good, bad, skipped);
	if (broken) printf("%d of the tests could not be run at all.\n", broken);
	return bad != 0 || broken != 0;
}
