/* Stress for the seccomp filters and namespaces of FreeBSD's Linux layer: many threads and processes installing
 * filters, making calls, starting, ending and being killed at once, for a number of seconds. It judges little itself;
 * it is for running under a kernel that checks (INVARIANTS, WITNESS) and looking afterwards at the kernel's messages
 * and at "vmstat -m | grep linux_". Static Linux program.   st SECONDS [filters|spaces|exec] */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static time_t until;
static char *self;
static unsigned seed;
static unsigned rnd(void) { return rand_r(&seed); }
static int install(unsigned long flags) {
	struct sock_filter f[] = { BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, nr)),
		BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, SYS_getpgrp, 0, 1), BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | 7),
		BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW) };
	struct sock_fprog p = { .len = 4, .filter = f };
	return syscall(SYS_seccomp, SECCOMP_SET_MODE_FILTER, flags, &p);
}
static void *caller(void *arg) { while (time(NULL) < until) { syscall(SYS_getppid); syscall(SYS_getpgrp); } return NULL; }
static void *adder(void *arg) { while (time(NULL) < until) { install((long)arg ? SECCOMP_FILTER_FLAG_TSYNC : 0); if (!(rnd() & 7)) sched_yield(); } return NULL; }
static void *brief(void *arg) { syscall(SYS_getpgrp); if ((long)arg) install(0); return NULL; }
static void *spawner(void *arg) {
	while (time(NULL) < until) { pthread_t t; if (!pthread_create(&t, NULL, brief, (void *)(long)(rnd() & 1))) pthread_join(t, NULL); }
	return NULL;
}
static void *forker(void *arg) {
	while (time(NULL) < until) {
		pid_t pid = fork();
		if (pid == 0) { syscall(SYS_getpgrp); install(0); _exit(0); }
		if (pid > 0) { if (!(rnd() & 3)) kill(pid, SIGKILL); waitpid(pid, NULL, 0); }
	}
	return NULL;
}
static int filters(void) {             /* one process: callers, adders with and without TSYNC, threads and children coming and going */
	pthread_t t[10]; int n = 0;
	prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0);
	for (int i = 0; i < 3; i++) pthread_create(&t[n++], NULL, caller, NULL);
	pthread_create(&t[n++], NULL, adder, (void *)0L); pthread_create(&t[n++], NULL, adder, (void *)1L); pthread_create(&t[n++], NULL, adder, (void *)1L);
	pthread_create(&t[n++], NULL, spawner, NULL); pthread_create(&t[n++], NULL, spawner, NULL);
	pthread_create(&t[n++], NULL, forker, NULL);
	for (int i = 0; i < n; i++) pthread_join(t[i], NULL);
	return 0;
}
static void *own(void *arg) { install(0); return NULL; }
static int tsyncs(void) {              /* threads that take a filter of their own and end, while another asks for one for all of them */
	unsigned long rounds = 0, named = 0;
	while (time(NULL) < until) {
		pid_t pid = fork();
		if (pid == 0) {
			pthread_t t[8];
			prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0);
			int hit = 0;
			for (int k = 0; k < 40; k++) {
				int n = 0;
				for (int i = 0; i < 8; i++) if (pthread_create(&t[n], NULL, own, NULL) == 0) n++;
				for (int i = 0; i < 12; i++) if (install(SECCOMP_FILTER_FLAG_TSYNC) > 0) hit = 1;   /* a thread's id: it went its own way */
				for (int i = 0; i < n; i++) pthread_join(t[i], NULL);
			}
			_exit(hit);
		}
		int st; if (pid < 0 || waitpid(pid, &st, 0) != pid) return 1;
		if (!WIFEXITED(st)) { printf("tsyncs: a round ended badly (status %#x)\n", st); fflush(stdout); return 1; }
		rounds++; named += WEXITSTATUS(st);
	}
	printf("tsyncs: %lu rounds, in %lu a thread was named\n", rounds, named); fflush(stdout);
	return 0;
}
static int spaces(void) {              /* pid namespaces whose process 1 ends while its members are still making more */
	unsigned long rounds = 0, late = 0;
	prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0);
	while (time(NULL) < until) {
		int p[2]; if (pipe(p)) return 2;
		pid_t pid = syscall(SYS_clone, CLONE_NEWUSER | CLONE_NEWPID | (rnd() & 1 ? CLONE_NEWNET : 0) | SIGCHLD, 0, 0, 0, 0);
		if (pid < 0) return 3;
		if (pid == 0) {                                                                 /* process 1 */
			close(p[0]);
			for (int i = 0; i < 4; i++) if (fork() == 0) {
				for (;;) { pid_t k = fork(); if (k == 0) { if (rnd() & 1) pause(); _exit(0); } if (k < 0) usleep(100); else if (rnd() & 1) waitpid(k, NULL, WNOHANG); }
			}
			if (rnd() & 1) syscall(SYS_clone, CLONE_NEWPID | SIGCHLD, 0, 0, 0, 0) == 0 ? pause() : 0;       /* and a namespace inside */
			usleep(rnd() % 3000);
			_exit(0);
		}
		close(p[1]);
		waitpid(pid, NULL, 0);
		char c; struct timespec a, b; clock_gettime(CLOCK_MONOTONIC, &a);
		alarm(20);                                                                      /* everything inside held the pipe: it must close */
		if (read(p[0], &c, 1) != 0) { printf("spaces: members outlived their process 1\n"); fflush(stdout); return 4; }
		alarm(0); clock_gettime(CLOCK_MONOTONIC, &b); if (b.tv_sec - a.tv_sec >= 2) late++;
		close(p[0]); rounds++;
	}
	printf("spaces: %lu namespaces made and ended, %lu slow to empty\n", rounds, late); fflush(stdout);
	return 0;
}
static int execs(void) {               /* a filtered program with threads running turns into itself again and again */
	pthread_t t;
	prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0);
	if (time(NULL) >= until) return 0;
	for (int i = 0; i < 3; i++) pthread_create(&t, NULL, caller, NULL);
	pthread_create(&t, NULL, adder, (void *)1L);
	usleep(rnd() % 20000);
	char when[32]; snprintf(when, sizeof when, "%ld", (long)until);
	execl(self, self, "0", "exec", when, (char *)NULL);
	return 5;
}

int main(int argc, char **argv) {
	int secs = argc > 1 ? atoi(argv[1]) : 10;
	const char *what = argc > 2 ? argv[2] : "all";
	self = argv[0]; seed = getpid() ^ time(NULL);
	until = argc > 3 ? atol(argv[3]) : time(NULL) + secs;
	if (!strcmp(what, "exec")) return execs();
	int bad = 0;
	pid_t kids[16]; int n = 0;
	if (!strcmp(what, "all") || !strcmp(what, "filters")) for (int i = 0; i < 4; i++) if ((kids[n++] = fork()) == 0) _exit(filters());
	if (!strcmp(what, "all") || !strcmp(what, "tsyncs")) for (int i = 0; i < 2; i++) if ((kids[n++] = fork()) == 0) _exit(tsyncs());
	if (!strcmp(what, "all") || !strcmp(what, "spaces")) for (int i = 0; i < 3; i++) if ((kids[n++] = fork()) == 0) _exit(spaces());
	if (!strcmp(what, "all") || !strcmp(what, "execs")) for (int i = 0; i < 3; i++) if ((kids[n++] = fork()) == 0) _exit(execs());
	for (int i = 0; i < n; i++) { int st; waitpid(kids[i], &st, 0); if (!WIFEXITED(st) || WEXITSTATUS(st)) { bad++; printf("part %d ended badly (status %#x)\n", i, st); } }
	printf("stress %s for %d s: %s\n", what, secs, bad ? "NOT GOOD" : "ran through");
	return bad != 0;
}
