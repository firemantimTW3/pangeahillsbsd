/* Seccomp filter programs made at random, and what comes of them: whether each is taken, and what a few system calls
 * then answer. Everything follows from the number given, so the same run on Linux and on FreeBSD's Linux layer must
 * print the same, line for line; compare the two outputs. Static Linux program.
 *   fz FIRST COUNT     prints one line per case, FIRST .. FIRST+COUNT-1; with FZ_SHOW set, each program too */
#define _GNU_SOURCE
#include <errno.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <signal.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>

static uint64_t state;
static uint32_t rnd(void) { state ^= state << 13; state ^= state >> 7; state ^= state << 17; return (uint32_t)(state >> 16); }
static uint32_t upto(uint32_t n) { return rnd() % n; }                 /* 0 .. n-1 */
#define PICK(a) ((a)[upto(sizeof(a) / sizeof((a)[0]))])

static const uint16_t plain[] = {      /* instructions without a jump, a return or a place in memory */
	BPF_LD | BPF_W | BPF_LEN, BPF_LDX | BPF_W | BPF_LEN, BPF_LD | BPF_IMM, BPF_LDX | BPF_IMM, BPF_MISC | BPF_TAX, BPF_MISC | BPF_TXA,
	BPF_ALU | BPF_ADD | BPF_K, BPF_ALU | BPF_ADD | BPF_X, BPF_ALU | BPF_SUB | BPF_K, BPF_ALU | BPF_SUB | BPF_X, BPF_ALU | BPF_MUL | BPF_K,
	BPF_ALU | BPF_MUL | BPF_X, BPF_ALU | BPF_DIV | BPF_K, BPF_ALU | BPF_DIV | BPF_X, BPF_ALU | BPF_AND | BPF_K, BPF_ALU | BPF_AND | BPF_X,
	BPF_ALU | BPF_OR | BPF_K, BPF_ALU | BPF_OR | BPF_X, BPF_ALU | BPF_XOR | BPF_K, BPF_ALU | BPF_XOR | BPF_X, BPF_ALU | BPF_LSH | BPF_K,
	BPF_ALU | BPF_LSH | BPF_X, BPF_ALU | BPF_RSH | BPF_K, BPF_ALU | BPF_RSH | BPF_X, BPF_ALU | BPF_NEG,
	BPF_ALU | BPF_MOD | BPF_K, BPF_ALU | BPF_MOD | BPF_X, BPF_LD | BPF_B | BPF_ABS, BPF_LD | BPF_H | BPF_ABS, BPF_LD | BPF_W | BPF_IND,
	BPF_LDX | BPF_B | BPF_MSH, BPF_RET | BPF_X, BPF_MISC | 0x10 };
static const uint16_t stores[] = { BPF_LD | BPF_MEM, BPF_LDX | BPF_MEM, BPF_ST, BPF_STX };
static const uint16_t jumps[] = { BPF_JMP | BPF_JEQ | BPF_K, BPF_JMP | BPF_JEQ | BPF_X, BPF_JMP | BPF_JGE | BPF_K, BPF_JMP | BPF_JGE | BPF_X,
	BPF_JMP | BPF_JGT | BPF_K, BPF_JMP | BPF_JGT | BPF_X, BPF_JMP | BPF_JSET | BPF_K, BPF_JMP | BPF_JSET | BPF_X };
static const uint32_t actions[] = { SECCOMP_RET_ALLOW, SECCOMP_RET_ALLOW, SECCOMP_RET_ALLOW, SECCOMP_RET_ERRNO | 1, SECCOMP_RET_ERRNO | 4095,
	SECCOMP_RET_ERRNO | 4096, SECCOMP_RET_ERRNO | 0xffff, SECCOMP_RET_ERRNO, SECCOMP_RET_TRAP | 9, SECCOMP_RET_KILL_THREAD,
	SECCOMP_RET_KILL_PROCESS, SECCOMP_RET_LOG, SECCOMP_RET_TRACE | 3, SECCOMP_RET_USER_NOTIF, 0x7ffe0000, 0x00010000, 0x80010000, 0xffffffff };
static const long calls[] = { SYS_getppid, SYS_getuid, SYS_getpgrp, SYS_sched_yield, SYS_getppid, 1023 };
#define CALLS (sizeof(calls) / sizeof(calls[0]))
static uint32_t number(void) {         /* a constant worth comparing with */
	switch (upto(8)) {
	case 0: return 0;
	case 1: return 1;
	case 2: return 0xffffffff;
	case 3: return 0x80000000;
	case 4: return PICK(calls);
	case 5: return upto(64);
	default: return rnd();
	}
}
#define SOUND 25                        /* so many at the start of "plain" are instructions a seccomp filter may hold */
static uint32_t offset(int wild) { return !wild || upto(10) ? 4 * upto(16) : upto(80); }    /* in struct seccomp_data, mostly */
static uint32_t verdict(void) { return upto(12) ? PICK(actions) : rnd(); }

static struct sock_filter one(unsigned left, int wild) {              /* one instruction, with "left" more after it */
	struct sock_filter f = { 0, 0, 0, 0 };
	switch (upto(10)) {
	case 0: case 1: f.code = BPF_LD | BPF_W | BPF_ABS; f.k = offset(wild); break;
	case 2: f.code = PICK(stores); f.k = !wild || upto(20) ? upto(16) : upto(40); break;
	case 3: case 4: f.code = PICK(jumps); f.k = number(); f.jt = left ? upto(left) : 0; f.jf = left ? upto(left) : 0;
		if (wild && !upto(4)) f.jt = rnd();
		if (wild && !upto(4)) f.jf = rnd();
		break;
	case 5: f.code = BPF_JMP | BPF_JA; f.k = left ? upto(left) : 0; if (wild && !upto(4)) f.k = rnd(); break;
	case 6: f.code = upto(2) ? BPF_RET | BPF_K : BPF_RET | BPF_A; f.k = verdict(); break;
	default: f.code = wild && !upto(6) ? PICK(plain) : plain[upto(SOUND)]; f.k = upto(3) ? number() : upto(40); break;
	}
	if (f.code == (BPF_ALU | BPF_DIV | BPF_K) && !wild && f.k == 0) f.k = 7;
	if ((f.code == (BPF_ALU | BPF_LSH | BPF_K) || f.code == (BPF_ALU | BPF_RSH | BPF_K)) && !wild) f.k &= 31;
	if (wild && !upto(30)) f.code = rnd();
	return f;
}
static unsigned make(struct sock_filter *f, int kind) {
	unsigned n = 0, len;
	switch (kind) {
	case 0:                             /* anything at all */
		len = 1 + upto(8);
		for (; n < len; n++) { f[n].code = upto(2) ? rnd() : PICK(plain); f[n].jt = rnd(); f[n].jf = rnd(); f[n].k = rnd(); }
		return upto(50) ? n : 0;
	case 1: case 2:                     /* built to be taken (1), or nearly (2) */
		len = 2 + upto(40);
		for (; n < len - 1; n++) f[n] = one(len - n - 2, kind == 2);
		f[n].code = upto(8) || kind == 1 ? (upto(3) ? BPF_RET | BPF_K : BPF_RET | BPF_A) : PICK(plain);
		f[n].jt = f[n].jf = 0; f[n].k = verdict(); n++;
		return n;
	case 3:                             /* by the number of the call */
		f[n++] = (struct sock_filter)BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, nr));
		for (len = 1 + upto(6); len; len--) {
			f[n++] = (struct sock_filter)BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, upto(6) ? PICK(calls) : SYS_seccomp, 0, 1);
			f[n++] = (struct sock_filter)BPF_STMT(BPF_RET | BPF_K, verdict());
		}
		f[n++] = (struct sock_filter)BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW);
		return n;
	default:                            /* arithmetic on what the filter is told; the result comes back as the errno */
		f[n++] = (struct sock_filter)BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, nr));
		f[n++] = (struct sock_filter)BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, SYS_getppid, 1, 0);
		f[n++] = (struct sock_filter)BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW);
		for (len = 3 + upto(30); len; len--) {
			struct sock_filter g;
			do g = one(0, 0); while (BPF_CLASS(g.code) == BPF_JMP || BPF_CLASS(g.code) == BPF_RET);
			f[n++] = g;
		}
		f[n++] = (struct sock_filter)BPF_STMT(BPF_ALU | BPF_AND | BPF_K, 0xfff);
		f[n++] = (struct sock_filter)BPF_STMT(BPF_ALU | BPF_OR | BPF_K, SECCOMP_RET_ERRNO);
		f[n++] = (struct sock_filter)BPF_STMT(BPF_RET | BPF_A, 0);
		return n;
	}
}

struct seen { volatile int at; volatile long installed[3]; volatile long answer[CALLS]; };

int main(int argc, char **argv) {
	unsigned long first = argc > 1 ? strtoul(argv[1], NULL, 0) : 0, count = argc > 2 ? strtoul(argv[2], NULL, 0) : 1000;
	struct rlimit none = { 0, 0 }; setrlimit(RLIMIT_CORE, &none);
	struct seen *seen = mmap(NULL, sizeof *seen, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANONYMOUS, -1, 0);
	if (seen == MAP_FAILED) return 2;
	for (unsigned long i = first; i < first + count; i++) {
		static struct sock_filter f[3][64];
		unsigned n[3], filters, kind;
		unsigned long a[CALLS][6], sum = 0;
		state = 0x9e3779b97f4a7c15ULL * (i + 1); rnd(); rnd();
		kind = upto(5); filters = 1 + (upto(4) == 0) + (upto(8) == 0);
		for (unsigned k = 0; k < filters; k++) n[k] = make(f[k], k == 0 ? kind : upto(5));
		for (unsigned c = 0; c < CALLS; c++) for (int j = 0; j < 6; j++) a[c][j] = upto(3) ? number() : ((unsigned long)rnd() << 32 | rnd());
		for (unsigned k = 0; k < filters; k++) for (unsigned j = 0; j < n[k] * sizeof f[0][0]; j++) sum = sum * 31 + ((unsigned char *)f[k])[j];
		if (getenv("FZ_SHOW"))                                                             /* the programs themselves */
			for (unsigned k = 0; k < filters; k++) for (unsigned j = 0; j < n[k]; j++)
				printf("    %u.%-2u code %04x jt %3u jf %3u k %08x\n", k, j, f[k][j].code, f[k][j].jt, f[k][j].jf, f[k][j].k);
		memset(seen, 0, sizeof *seen);
		fflush(stdout);
		pid_t pid = fork();
		if (pid < 0) { printf("%lu fork failed\n", i); return 2; }
		if (pid == 0) {
			prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0);
			for (unsigned k = 0; k < filters; k++) {
				static struct sock_fprog p;                                             /* at a fixed place: a filter sees its address */
				p.len = n[k]; p.filter = f[k];
				seen->at = 1 + k; errno = 0;
				long r = syscall(SYS_seccomp, SECCOMP_SET_MODE_FILTER, 0, &p, 0, 0, 0);
				seen->installed[k] = r == 0 ? 0 : r == -1 ? -errno : 9999;
			}
			for (unsigned c = 0; c < CALLS; c++) {
				seen->at = 10 + c; errno = 0;
				long r = syscall(calls[c], a[c][0], a[c][1], a[c][2], a[c][3], a[c][4], a[c][5]);
				seen->answer[c] = r == -1 ? -errno : r == 0 ? 0 : 1;                    /* an id is "1": they differ from run to run */
			}
			seen->at = 99;
			__builtin_trap();                                                               /* an end that asks no system call */
		}
		int st; while (waitpid(pid, &st, 0) == -1 && errno == EINTR);
		printf("%lu k%u n%u,%u,%u %08lx in %ld,%ld,%ld at %d:", i, kind, n[0], filters > 1 ? n[1] : 0, filters > 2 ? n[2] : 0, sum & 0xffffffff,
		    seen->installed[0], seen->installed[1], seen->installed[2], seen->at);
		for (unsigned c = 0; c < CALLS; c++) printf(" %ld", seen->answer[c]);
		printf(" end %s%d\n", WIFSIGNALED(st) ? "sig" : "exit", WIFSIGNALED(st) ? WTERMSIG(st) : WEXITSTATUS(st));
	}
	return 0;
}
