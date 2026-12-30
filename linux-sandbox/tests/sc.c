/* Tests for seccomp filter mode in FreeBSD's Linux layer. Static Linux program; prints one line per test. */
#define _GNU_SOURCE
#include <errno.h>
#include <linux/audit.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <pthread.h>
#include <semaphore.h>
#include <signal.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <time.h>
#include <ucontext.h>
#ifndef SYS_SECCOMP
#define SYS_SECCOMP 1
#endif
#include <unistd.h>

static int good, bad, skipped, broken;
#define BROKEN 0xffff                     /* a wait status that no test asks for: neither exited nor a signal there is */
static void judge(const char *name, int ok, const char *fmt, ...) {
	(void)fmt;
	printf("  %s  %s\n", ok ? "GOOD    " : "NOT GOOD", name);
	fflush(stdout);
	if (ok) good++; else bad++;
}
#define LOAD(off) BPF_STMT(BPF_LD | BPF_W | BPF_ABS, (off))
#define NR offsetof(struct seccomp_data, nr)
#define ARCH offsetof(struct seccomp_data, arch)
#define ARG(n) (offsetof(struct seccomp_data, args) + 8 * (n))
#define RET(v) BPF_STMT(BPF_RET | BPF_K, (v))
#define IFNR(nr, act) BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, (nr), 0, 1), RET(act)

static int install(struct sock_filter *f, unsigned n, unsigned long flags, int by_prctl) {
	struct sock_fprog p = { .len = n, .filter = f };
	if (by_prctl) return prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &p);
	return syscall(SYS_seccomp, SECCOMP_SET_MODE_FILTER, flags, &p);
}
#define N(a) (sizeof(a) / sizeof((a)[0]))

/* each test in a child, so that its filters end with it; the child's exit code is the verdict */
static int in_child(int (*fn)(void)) {
	fflush(stdout);
	pid_t pid = fork(), got;
	if (pid == 0) _exit(fn());
	int st = BROKEN;
	if (pid > 0) do got = waitpid(pid, &st, 0); while (got == -1 && errno == EINTR);
	if (pid < 0 || got != pid) { st = BROKEN; broken++; printf("  (the test itself could not be run: %s)\n", strerror(errno)); }
	return st;
}
#define EXITED(st, code) (WIFEXITED(st) && WEXITSTATUS(st) == (code))

static int t_probe(void) {
	int r = 0;
	errno = 0; if (!(prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, NULL) == -1 && errno == EFAULT)) r |= 1;
	errno = 0; if (!(syscall(SYS_seccomp, SECCOMP_SET_MODE_FILTER, 0, NULL) == -1 && errno == EFAULT)) r |= 2;
	errno = 0; if (!(syscall(SYS_seccomp, SECCOMP_SET_MODE_FILTER, SECCOMP_FILTER_FLAG_TSYNC, NULL) == -1 && errno == EFAULT)) r |= 4;
	errno = 0; if (!(syscall(SYS_seccomp, SECCOMP_SET_MODE_FILTER, SECCOMP_FILTER_FLAG_SPEC_ALLOW, NULL) == -1 && errno == EFAULT)) r |= 8;
	errno = 0; if (!(syscall(SYS_seccomp, SECCOMP_SET_MODE_FILTER, 0x8000, NULL) == -1 && errno == EINVAL)) r |= 16;
	struct sock_fprog none = { .len = 0, .filter = NULL };                    /* a length that cannot be: that, not the pointer */
	errno = 0; if (!(syscall(SYS_seccomp, SECCOMP_SET_MODE_FILTER, 0, &none) == -1 && errno == EINVAL)) r |= 32;
	if (prctl(PR_GET_SECCOMP) != 0) r |= 64;
	return r;
}
static int t_needs_nnp(void) {
	struct sock_filter f[] = { RET(SECCOMP_RET_ALLOW) };
	if (getuid() == 0) return 0;           /* root may */
	errno = 0;
	if (!(install(f, N(f), 0, 1) == -1 && errno == EACCES)) return 1;
	struct sock_fprog p = { .len = 1, .filter = (void *)8 };                  /* asked before the program is even looked at */
	errno = 0;
	return syscall(SYS_seccomp, SECCOMP_SET_MODE_FILTER, 0, &p) == -1 && errno == EACCES ? 0 : 2;
}
static int t_nnp(void) {
	if (prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0) != 0) return 1;
	errno = 0; if (!(prctl(PR_SET_NO_NEW_PRIVS, 1, 1, 0, 0) == -1 && errno == EINVAL)) return 4;   /* the arguments not used must be 0 */
	errno = 0; if (!(prctl(PR_SET_NO_NEW_PRIVS, 0, 0, 0, 0) == -1 && errno == EINVAL)) return 5;   /* and it cannot be switched off */
	errno = 0; if (!(prctl(PR_GET_NO_NEW_PRIVS, 1, 0, 0, 0) == -1 && errno == EINVAL)) return 6;
	if (prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0) != 0) return 7;
	if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0) return 2;
	if (prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0) != 1) return 3;
	return 0;
}
static int nnp(void);
static int t_log(void) {                  /* LOG lets the call through; a filter may ask for what it refuses to be put on record */
	struct sock_filter f[] = { LOAD(NR), IFNR(SYS_getppid, SECCOMP_RET_LOG), IFNR(SYS_getpgrp, SECCOMP_RET_ERRNO | 78), RET(SECCOMP_RET_ALLOW) };
	nnp();
	if (install(f, N(f), SECCOMP_FILTER_FLAG_LOG, 0) != 0) return 1;
	if (syscall(SYS_getppid) <= 0) return 2;
	errno = 0;
	return syscall(SYS_getpgrp) == -1 && errno == 78 ? 0 : 3;
}
static int nnp(void) { return prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0); }

static int t_errno(void) {
	struct sock_filter f[] = { LOAD(NR), IFNR(SYS_getppid, SECCOMP_RET_ERRNO | 77), RET(SECCOMP_RET_ALLOW) };
	nnp();
	if (install(f, N(f), 0, 1) != 0) return 1;
	if (prctl(PR_GET_SECCOMP) != 2) return 2;
	errno = 0;
	if (!(syscall(SYS_getppid) == -1 && errno == 77)) return 3;
	if (getpid() <= 0) return 4;               /* others go through */
	return 0;
}
static int t_errno_zero(void) {           /* ERRNO with 0: the call is skipped and "succeeds" */
	struct sock_filter f[] = { LOAD(NR), IFNR(SYS_getppid, SECCOMP_RET_ERRNO | 0), RET(SECCOMP_RET_ALLOW) };
	nnp();
	if (install(f, N(f), 0, 0) != 0) return 1;
	return syscall(SYS_getppid) == 0 ? 0 : 2;
}
static int t_arch(void) {
	struct sock_filter f[] = { LOAD(ARCH), BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, AUDIT_ARCH_X86_64, 1, 0), RET(SECCOMP_RET_KILL_PROCESS), RET(SECCOMP_RET_ALLOW) };
	nnp();
	if (install(f, N(f), 0, 0) != 0) return 1;
	return getpid() > 0 ? 0 : 2;
}
static int t_args(void) {                 /* the filter sees the arguments: dup(77) refused, dup(0) fine */
	struct sock_filter f[] = { LOAD(NR), BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, SYS_dup, 0, 3), LOAD(ARG(0)),
	    BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, 77, 0, 1), RET(SECCOMP_RET_ERRNO | 99), RET(SECCOMP_RET_ALLOW) };
	nnp();
	if (install(f, N(f), 0, 0) != 0) return 1;
	errno = 0;
	if (!(dup(77) == -1 && errno == 99)) return 2;
	int d = dup(0);
	return d >= 0 ? 0 : 3;
}
static volatile int trap_seen;
static struct { int signo, code, err, nr; unsigned arch; void *addr; long rax, rip, rdi; } T;
static void on_sigsys(int signo, siginfo_t *si, void *vctx) {
	ucontext_t *c = vctx;
	T.signo = signo; T.code = si->si_code; T.err = si->si_errno; T.nr = si->si_syscall; T.arch = si->si_arch; T.addr = si->si_call_addr;
	T.rax = c->uc_mcontext.gregs[REG_RAX]; T.rip = c->uc_mcontext.gregs[REG_RIP]; T.rdi = c->uc_mcontext.gregs[REG_RDI];
	c->uc_mcontext.gregs[REG_RAX] = 4242;      /* what the call is to answer */
	trap_seen++;
}
static int t_trap(void) {
	struct sock_filter f[] = { LOAD(NR), IFNR(SYS_dup, SECCOMP_RET_TRAP | 9), RET(SECCOMP_RET_ALLOW) };
	struct sigaction sa = { .sa_sigaction = on_sigsys, .sa_flags = SA_SIGINFO | SA_NODEFER };
	sigaction(SIGSYS, &sa, NULL);
	nnp();
	if (install(f, N(f), 0, 0) != 0) return 1;
	long r = syscall(SYS_dup, 55);
	if (trap_seen != 1) return 2;
	if (r != 4242) return 3;
	if (T.signo != SIGSYS || T.code != SYS_SECCOMP) return 4;
	if (T.err != 9) return 5;
	if (T.nr != SYS_dup || T.arch != AUDIT_ARCH_X86_64) return 6;
	if (T.rax != SYS_dup) return 7;
	if ((long)T.addr != T.rip) return 8;
	if (T.rdi != 55) return 9;
	r = syscall(SYS_dup, 56);                  /* and again: the handler is still usable */
	return trap_seen == 2 && r == 4242 ? 0 : 10;
}
static int t_trap_unhandled(void) {       /* nobody catches it: the process ends by SIGSYS */
	struct sock_filter f[] = { LOAD(NR), IFNR(SYS_getppid, SECCOMP_RET_TRAP), RET(SECCOMP_RET_ALLOW) };
	nnp(); install(f, N(f), 0, 0);
	syscall(SYS_getppid);
	return 0;
}
static int t_trap_blocked(void) {         /* blocked and caught: it still ends, as in Linux */
	struct sock_filter f[] = { LOAD(NR), IFNR(SYS_getppid, SECCOMP_RET_TRAP), RET(SECCOMP_RET_ALLOW) };
	struct sigaction sa = { .sa_sigaction = on_sigsys, .sa_flags = SA_SIGINFO };
	sigset_t m; sigemptyset(&m); sigaddset(&m, SIGSYS);
	sigaction(SIGSYS, &sa, NULL); sigprocmask(SIG_BLOCK, &m, NULL);
	nnp(); install(f, N(f), 0, 0);
	syscall(SYS_getppid);
	return 0;
}
static int t_kill(void) {
	struct sock_filter f[] = { LOAD(NR), IFNR(SYS_getppid, SECCOMP_RET_KILL_PROCESS), RET(SECCOMP_RET_ALLOW) };
	nnp(); install(f, N(f), 0, 0);
	syscall(SYS_getppid);
	return 0;
}
static int t_kill_thread(void) {
	struct sock_filter f[] = { LOAD(NR), IFNR(SYS_getppid, SECCOMP_RET_KILL_THREAD), RET(SECCOMP_RET_ALLOW) };
	nnp(); install(f, N(f), 0, 0);
	syscall(SYS_getppid);
	return 0;
}
static int t_fork(void) {                 /* a child has the filter */
	struct sock_filter f[] = { LOAD(NR), IFNR(SYS_getppid, SECCOMP_RET_ERRNO | 61), RET(SECCOMP_RET_ALLOW) };
	nnp(); if (install(f, N(f), 0, 0) != 0) return 1;
	pid_t pid = fork();
	if (pid == 0) { errno = 0; _exit(syscall(SYS_getppid) == -1 && errno == 61 ? 0 : 1); }
	int st; waitpid(pid, &st, 0);
	return EXITED(st, 0) ? 0 : 2;
}
static void *th_check(void *arg) { errno = 0; return (void *)(long)(syscall(SYS_getppid) == -1 && errno == (long)arg ? 0 : 1); }
static int t_thread(void) {               /* a thread made afterwards has the filter */
	struct sock_filter f[] = { LOAD(NR), IFNR(SYS_getppid, SECCOMP_RET_ERRNO | 62), RET(SECCOMP_RET_ALLOW) };
	nnp(); if (install(f, N(f), 0, 0) != 0) return 1;
	pthread_t t; void *r;
	pthread_create(&t, NULL, th_check, (void *)62L); pthread_join(t, &r);
	return r == NULL ? 0 : 2;
}
/* Two threads hand over to each other through these, and neither waits for the other longer than ten seconds. */
static sem_t go, done; static long th_result, th_tid, th_installed;
static int await(sem_t *s) {
	struct timespec ts; clock_gettime(CLOCK_REALTIME, &ts); ts.tv_sec += 10;
	int r; do r = sem_timedwait(s, &ts); while (r == -1 && errno == EINTR);
	return r;
}
static void *th_wait(void *arg) { if (await(&go)) return (void *)1; errno = 0; th_result = syscall(SYS_getppid) == -1 ? errno : 0; return NULL; }
static int two(pthread_t *t, void *(*fn)(void *)) { return sem_init(&go, 0, 0) || sem_init(&done, 0, 0) || pthread_create(t, NULL, fn, NULL); }
static int t_no_tsync(void) {             /* without TSYNC a thread that was there before does not get it */
	struct sock_filter f[] = { LOAD(NR), IFNR(SYS_getppid, SECCOMP_RET_ERRNO | 63), RET(SECCOMP_RET_ALLOW) };
	pthread_t t; void *r; if (two(&t, th_wait)) return 3;
	nnp(); if (install(f, N(f), 0, 0) != 0) return 1;
	sem_post(&go); if (pthread_join(t, &r) || r != NULL) return 4;
	return th_result == 0 ? 0 : 2;
}
static int t_tsync(void) {                /* with TSYNC it does */
	struct sock_filter f[] = { LOAD(NR), IFNR(SYS_getppid, SECCOMP_RET_ERRNO | 64), RET(SECCOMP_RET_ALLOW) };
	pthread_t t; void *r; if (two(&t, th_wait)) return 3;
	nnp(); if (install(f, N(f), SECCOMP_FILTER_FLAG_TSYNC, 0) != 0) return 1;
	sem_post(&go); if (pthread_join(t, &r) || r != NULL) return 4;
	return th_result == 64 ? 0 : 2;
}
static void *th_own(void *arg) {
	struct sock_filter f[] = { RET(SECCOMP_RET_ALLOW) };
	th_tid = syscall(SYS_gettid); th_installed = install(f, N(f), 0, 0);
	sem_post(&go); return (void *)(long)await(&done);
}
static int t_tsync_diverged(void) {       /* a thread with a filter of its own: TSYNC answers with its id and changes nothing */
	struct sock_filter f[] = { LOAD(NR), IFNR(SYS_getppid, SECCOMP_RET_ERRNO | 65), RET(SECCOMP_RET_ALLOW) };
	nnp(); pthread_t t; void *res; if (two(&t, th_own)) return 3;
	if (await(&go) || th_installed != 0) return 4;
	long r = install(f, N(f), SECCOMP_FILTER_FLAG_TSYNC, 0);
	int ok = r == th_tid && syscall(SYS_getppid) > 0;
	errno = 0; r = install(f, N(f), SECCOMP_FILTER_FLAG_TSYNC | SECCOMP_FILTER_FLAG_TSYNC_ESRCH, 0);
	ok = ok && r == -1 && errno == ESRCH;
	sem_post(&done); if (pthread_join(t, &res) || res != NULL) return 5;
	return ok ? 0 : 2;
}
static int t_stack(void) {                /* several filters: the strictest verdict counts, in either order */
	struct sock_filter a[] = { LOAD(NR), IFNR(SYS_getppid, SECCOMP_RET_ERRNO | 71), RET(SECCOMP_RET_ALLOW) };
	struct sock_filter b[] = { RET(SECCOMP_RET_ALLOW) };
	struct sock_filter c[] = { LOAD(NR), IFNR(SYS_getppid, SECCOMP_RET_KILL_PROCESS), IFNR(SYS_getuid, SECCOMP_RET_ERRNO | 72), RET(SECCOMP_RET_ALLOW) };
	nnp();
	if (install(a, N(a), 0, 0) || install(b, N(b), 0, 0)) return 1;
	errno = 0; if (!(syscall(SYS_getppid) == -1 && errno == 71)) return 2;
	if (install(c, N(c), 0, 0)) return 3;
	errno = 0; if (!(syscall(SYS_getuid) == -1 && errno == 72)) return 4;
	syscall(SYS_getppid);                      /* killed here */
	return 5;
}
static struct sock_filter longest[4096];
static int t_path(void) {                 /* how much fits: every program's length, and 4 more for each one before it, up to 32768 */
	struct sock_filter one[] = { RET(SECCOMP_RET_ALLOW) };
	for (int i = 0; i < 4096; i++) longest[i] = (struct sock_filter)RET(SECCOMP_RET_ALLOW);
	nnp();
	/* A Linux that makes machine code of filters can run out of the memory it allows for that long before (seen: after 3). */
	for (int i = 0; i < 7; i++) if (install(longest, 4092, 0, 0)) return i >= 3 && errno == ENOMEM ? 77 : 1 + i;
	if (install(longest, 4096, 0, 0)) return errno == ENOMEM && access("/proc/sys/net/core/bpf_jit_enable", F_OK) == 0 ? 77 : 8;   /* 7 x 4092 + 4096 + 7 x 4 = 32768: the last that fits */
	errno = 0; if (!(install(one, 1, 0, 0) == -1 && errno == ENOMEM)) return 9;
	return syscall(SYS_getppid) > 0 ? 0 : 10;
}
static int t_bad_programs(void) {
	struct sock_filter jump_out[] = { BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, 0, 5, 0), RET(SECCOMP_RET_ALLOW) };
	struct sock_filter ja_out[] = { BPF_STMT(BPF_JMP | BPF_JA, 1), RET(SECCOMP_RET_ALLOW) };
	struct sock_filter no_ret[] = { LOAD(NR) };
	struct sock_filter unaligned[] = { LOAD(2), RET(SECCOMP_RET_ALLOW) };
	struct sock_filter beyond[] = { LOAD(64), RET(SECCOMP_RET_ALLOW) };
	struct sock_filter byte_load[] = { BPF_STMT(BPF_LD | BPF_B | BPF_ABS, 0), RET(SECCOMP_RET_ALLOW) };
	struct sock_filter ind_load[] = { BPF_STMT(BPF_LD | BPF_W | BPF_IND, 0), RET(SECCOMP_RET_ALLOW) };
	struct sock_filter div0[] = { BPF_STMT(BPF_ALU | BPF_DIV | BPF_K, 0), RET(SECCOMP_RET_ALLOW) };
	struct sock_filter mem[] = { BPF_STMT(BPF_ST, 16), RET(SECCOMP_RET_ALLOW) };
	struct sock_filter junk[] = { BPF_STMT(0xffff, 0), RET(SECCOMP_RET_ALLOW) };
	struct sock_filter ok[] = { RET(SECCOMP_RET_ALLOW) };
	static struct sock_filter big[4097];
	struct { struct sock_filter *f; unsigned n; } all[] = { {jump_out, N(jump_out)}, {ja_out, N(ja_out)}, {no_ret, N(no_ret)}, {unaligned, N(unaligned)}, {beyond, N(beyond)},
	    {byte_load, N(byte_load)}, {ind_load, N(ind_load)}, {div0, N(div0)}, {mem, N(mem)}, {junk, N(junk)}, {ok, 0}, {big, 4097} };
	for (unsigned i = 0; i < 4097; i++) big[i] = (struct sock_filter)RET(SECCOMP_RET_ALLOW);
	nnp();
	for (unsigned i = 0; i < N(all); i++) { errno = 0; if (!(install(all[i].f, all[i].n, 0, 0) == -1 && errno == EINVAL)) return 10 + i; }
	struct sock_fprog p = { .len = 1, .filter = (void *)8 };
	errno = 0; if (!(syscall(SYS_seccomp, SECCOMP_SET_MODE_FILTER, 0, &p) == -1 && errno == EFAULT)) return 3;
	if (prctl(PR_GET_SECCOMP) != 0) return 4;  /* none of them was installed */
	if (install(big, 4096, 0, 0) != 0) return 5;   /* the largest allowed is */
	return 0;
}
static int t_math(void) {                 /* the interpreter: memory, arithmetic, jumps on X; allows only when it all adds up */
	struct sock_filter f[] = {
	    BPF_STMT(BPF_LD | BPF_IMM, 40), BPF_STMT(BPF_ST, 3), BPF_STMT(BPF_LDX | BPF_IMM, 2), BPF_STMT(BPF_LD | BPF_MEM, 3),
	    BPF_STMT(BPF_ALU | BPF_ADD | BPF_X, 0),                  /* 42 */
	    BPF_STMT(BPF_ALU | BPF_MUL | BPF_K, 3),                  /* 126 */
	    BPF_STMT(BPF_ALU | BPF_DIV | BPF_X, 0),                  /* 63 */
	    BPF_STMT(BPF_ALU | BPF_LSH | BPF_K, 4),                  /* 1008 */
	    BPF_STMT(BPF_ALU | BPF_RSH | BPF_X, 0),                  /* 252 */
	    BPF_STMT(BPF_ALU | BPF_XOR | BPF_K, 0xff),               /* 3 */
	    BPF_STMT(BPF_ALU | BPF_OR | BPF_K, 8),                   /* 11 */
	    BPF_STMT(BPF_ALU | BPF_AND | BPF_K, 9),                  /* 9 */
	    BPF_STMT(BPF_ALU | BPF_SUB | BPF_K, 7),                  /* 2 */
	    BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_X, 0, 0, 5),
	    BPF_STMT(BPF_ALU | BPF_NEG, 0),                          /* 0xfffffffe */
	    BPF_JUMP(BPF_JMP | BPF_JGT | BPF_K, 0xfffffffd, 0, 3),
	    BPF_STMT(BPF_MISC | BPF_TAX, 0), BPF_STMT(BPF_LD | BPF_W | BPF_LEN, 0),
	    BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, 64, 1, 0),
	    RET(SECCOMP_RET_KILL_PROCESS), RET(SECCOMP_RET_ALLOW) };
	nnp(); if (install(f, N(f), 0, 0) != 0) return 1;
	return getpid() > 0 ? 0 : 2;
}
static int t_div_by_x0(void) {            /* a division by a zero found only when it runs kills */
	struct sock_filter f[] = { LOAD(NR), BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, SYS_getppid, 0, 2), BPF_STMT(BPF_LDX | BPF_IMM, 0), BPF_STMT(BPF_ALU | BPF_DIV | BPF_X, 0), RET(SECCOMP_RET_ALLOW) };
	nnp(); install(f, N(f), 0, 0);
	syscall(SYS_getppid);
	return 0;
}
static int t_avail(void) {
	unsigned a = SECCOMP_RET_TRAP, b = 0x12340000;   /* b: no such action */
	if (syscall(SYS_seccomp, SECCOMP_GET_ACTION_AVAIL, 0, &a) != 0) return 1;
	errno = 0; if (!(syscall(SYS_seccomp, SECCOMP_GET_ACTION_AVAIL, 0, &b) == -1 && errno == EOPNOTSUPP)) return 2;
	return 0;
}
static char *self;
static int t_exec(void) {                 /* the filter is still there after execve */
	struct sock_filter f[] = { LOAD(NR), IFNR(SYS_getppid, SECCOMP_RET_ERRNO | 66), RET(SECCOMP_RET_ALLOW) };
	nnp(); if (install(f, N(f), 0, 0) != 0) return 1;
	execl(self, self, "after-exec", (char *)NULL);
	return 2;
}
static int t_exec_native(void) {          /* turning into a FreeBSD program under a filter ends the process */
	struct sock_filter f[] = { RET(SECCOMP_RET_ALLOW) };
	nnp(); if (install(f, N(f), 0, 0) != 0) return 1;
	execl("/native/true", "true", (char *)NULL);
	return 2;
}
static int t_restart(void) {              /* a call that is interrupted and started again is asked about again, and still works */
	struct sock_filter f[] = { RET(SECCOMP_RET_ALLOW) };
	nnp(); if (install(f, N(f), 0, 0) != 0) return 1;
	int p[2]; if (pipe(p)) return 2;
	pid_t pid = fork();
	if (pid == 0) { usleep(200000); kill(getppid(), SIGCHLD); usleep(200000); write(p[1], "x", 1); _exit(0); }
	struct sigaction sa = { .sa_handler = SIG_DFL, .sa_flags = SA_RESTART }; sigaction(SIGCHLD, &sa, NULL);
	char c = 0; long r = read(p[0], &c, 1);
	return r == 1 && c == 'x' ? 0 : 3;
}

int main(int argc, char **argv) {
	self = argv[0];
	if (argc > 1 && !strcmp(argv[1], "after-exec")) { errno = 0; return syscall(SYS_getppid) == -1 && errno == 66 && prctl(PR_GET_SECCOMP) == 2 ? 0 : 1; }
	int st;
	printf("seccomp filter mode\n");
	st = in_child(t_probe); judge("the probes programs use answer as Linux does", EXITED(st, 0), "");
	if (!EXITED(st, 0)) printf("            (probe bits %d)\n", WIFEXITED(st) ? WEXITSTATUS(st) : -1);
	judge("a filter needs no-new-privs or root", EXITED(in_child(t_needs_nnp), 0), "");
	judge("no-new-privs can be set and read", EXITED(in_child(t_nnp), 0), "");
	st = in_child(t_bad_programs); judge("programs that are not allowed are refused, the largest allowed is taken", EXITED(st, 0), "");
	if (!EXITED(st, 0)) printf("            (case %d)\n", WIFEXITED(st) ? WEXITSTATUS(st) : -1);
	judge("which actions there are can be asked", EXITED(in_child(t_avail), 0), "");
	judge("LOG lets the call through, and a filter that wants its refusals on record still refuses", EXITED(in_child(t_log), 0), "");
	st = in_child(t_errno); judge("ERRNO: the call fails with the filter's errno, others go through", EXITED(st, 0), "");
	if (!EXITED(st, 0)) printf("            (step %d)\n", WIFEXITED(st) ? WEXITSTATUS(st) : -1);
	judge("ERRNO 0: the call is skipped and answers 0", EXITED(in_child(t_errno_zero), 0), "");
	judge("the filter is told the architecture", EXITED(in_child(t_arch), 0), "");
	judge("the filter sees the arguments", EXITED(in_child(t_args), 0), "");
	judge("the interpreter computes as it should", EXITED(in_child(t_math), 0), "");
	st = in_child(t_trap); judge("TRAP: SIGSYS with everything a handler needs, and its answer becomes the call's", EXITED(st, 0), "");
	if (!EXITED(st, 0)) printf("            (step %d, signal %d)\n", WIFEXITED(st) ? WEXITSTATUS(st) : -1, WIFSIGNALED(st) ? WTERMSIG(st) : 0);
	st = in_child(t_trap_unhandled); judge("TRAP that nobody catches ends the process by SIGSYS", WIFSIGNALED(st) && WTERMSIG(st) == SIGSYS, "");
	st = in_child(t_trap_blocked); judge("TRAP while SIGSYS is blocked ends the process by SIGSYS", WIFSIGNALED(st) && WTERMSIG(st) == SIGSYS, "");
	st = in_child(t_kill); judge("KILL_PROCESS ends the process by SIGSYS", WIFSIGNALED(st) && WTERMSIG(st) == SIGSYS, "");
	st = in_child(t_kill_thread); judge("KILL_THREAD ends it too", WIFSIGNALED(st) && WTERMSIG(st) == SIGSYS, "");
	st = in_child(t_div_by_x0); judge("a division by zero inside a filter ends the process", WIFSIGNALED(st) && WTERMSIG(st) == SIGSYS, "");
	st = in_child(t_stack); judge("of several filters the strictest verdict counts", WIFSIGNALED(st) && WTERMSIG(st) == SIGSYS, "");
	if (!(WIFSIGNALED(st))) printf("            (step %d)\n", WIFEXITED(st) ? WEXITSTATUS(st) : -1);
	judge("a child process has the filter", EXITED(in_child(t_fork), 0), "");
	judge("a new thread has the filter", EXITED(in_child(t_thread), 0), "");
	judge("without TSYNC an older thread does not get it", EXITED(in_child(t_no_tsync), 0), "");
	judge("with TSYNC it does", EXITED(in_child(t_tsync), 0), "");
	judge("TSYNC with a thread that went its own way answers with that thread, or ESRCH", EXITED(in_child(t_tsync_diverged), 0), "");
	{ int st = in_child(t_path);
	  if (EXITED(st, 77)) { skipped++; printf("  (skipped: how many programs fit; this Linux has no memory left for filters before their lengths count)\n"); }
	  else judge("as many programs fit as Linux's count of their lengths allows, to the instruction", EXITED(st, 0), "status %#x", st); }
	judge("the filter is still there after execve", EXITED(in_child(t_exec), 0), "");
	st = in_child(t_exec_native);
	if (access("/native/true", X_OK) == 0) judge("execve of a FreeBSD program under a filter ends the process", WIFSIGNALED(st) && WTERMSIG(st) == SIGKILL, "");
	else { skipped++; printf("  (skipped: no FreeBSD program at /native/true; a check for this layer only)\n"); }
	judge("an interrupted call that starts again still works", EXITED(in_child(t_restart), 0), "");
	printf("\n%d good, %d not good, %d skipped.\n", good, bad, skipped);
	if (broken) printf("%d of the tests could not be run at all.\n", broken);
	return bad != 0 || broken != 0;
}
