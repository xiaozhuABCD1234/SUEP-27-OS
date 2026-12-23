/* SPDX-License-Identifier: BSD-2-Clause
 * SG2002 C906L host port.  The two-task preemptive design is adapted from
 * the PLCT RVOS scheduler; see LICENSE in this directory.
 */
#include "../common/layout.h"
#include "../common/mailbox.h"

typedef unsigned char uint8_t;
typedef unsigned int uint32_t;
typedef unsigned long long uint64_t;
typedef unsigned long uintptr_t;
#define UINT32_MAX 0xffffffffU

#define MSTATUS_MPIE (1ULL << 7)
#define MSTATUS_MPP  (3ULL << 11)
#define MIE_MTIE     (1ULL << 7)
#define MCAUSE_INT   (1ULL << 63)
#ifdef RVOS_QEMU
#define RVOS_MAILBOX VIRT_MAILBOX
#define RVOS_MTIMECMP VIRT_MTIMECMP
#define RVOS_TIME_HZ VIRT_TIME_HZ
#else
#define RVOS_MAILBOX SG_MAILBOX
#define RVOS_MTIMECMP SG_MTIMECMP
#define RVOS_TIME_HZ SG_TIME_HZ
#endif

struct trap_frame {
    uint64_t x[32];
    uint64_t mstatus;
    uint64_t mepc;
};

struct task {
    struct trap_frame frame;
    uint8_t stack[2048] __attribute__((aligned(16)));
};

static struct task tasks[2];
static volatile uint32_t *const mb = (volatile uint32_t *)(uintptr_t)RVOS_MAILBOX;
static volatile uint32_t task_count[2];
static volatile uint32_t current;
static volatile uint32_t switches;
static volatile uint32_t heartbeat;
static volatile uint64_t next_deadline;

extern void rvos_restore(struct trap_frame *frame) __attribute__((noreturn));

static inline uint64_t read_mtime(void)
{
    uint64_t value;
    __asm__ volatile ("rdtime %0" : "=r" (value));
    return value;
}

static void write_deadline(uint64_t deadline)
{
    volatile uint32_t *r = (volatile uint32_t *)(uintptr_t)RVOS_MTIMECMP;
    r[1] = UINT32_MAX;
    r[0] = (uint32_t)deadline;
    r[1] = (uint32_t)(deadline >> 32);
}

static void mailbox_publish(uint32_t state, uint64_t cause, uint64_t pc)
{
    uint32_t seq = mb[SG_MB_SEQUENCE];
    mb[SG_MB_SEQUENCE] = seq | 1U;
    __asm__ volatile ("fence iorw, iorw" ::: "memory");
    mb[SG_MB_MAGIC] = SG_MAILBOX_MAGIC;
    mb[SG_MB_VERSION] = SG_MAILBOX_VERSION;
    mb[SG_MB_STATE] = state;
    mb[SG_MB_HEARTBEAT] = heartbeat;
    mb[SG_MB_CURRENT] = current;
    mb[SG_MB_TASK_A] = task_count[0];
    mb[SG_MB_TASK_B] = task_count[1];
    mb[SG_MB_SWITCHES] = switches;
    mb[SG_MB_MCAUSE] = (uint32_t)cause;
    mb[SG_MB_MEPC] = (uint32_t)pc;
    mb[SG_MB_FLAGS] = (uint32_t)(cause >> 32);
    __asm__ volatile ("fence iorw, iorw" ::: "memory");
    mb[SG_MB_SEQUENCE] = (seq + 2U) & ~1U;
}

static void task_a(void)
{
    for (;;) {
        task_count[0]++;
        for (volatile unsigned i = 0; i < 2000; ++i) __asm__ volatile ("nop");
    }
}

static void task_b(void)
{
    for (;;) {
        task_count[1]++;
        for (volatile unsigned i = 0; i < 2000; ++i) __asm__ volatile ("addi zero, zero, 0");
    }
}

static void task_init(struct task *task, void (*entry)(void))
{
    task->frame.x[2] = (uintptr_t)&task->stack[sizeof(task->stack)];
    task->frame.x[1] = (uintptr_t)0;
    task->frame.mepc = (uintptr_t)entry;
    task->frame.mstatus = (3ULL << 11) | MSTATUS_MPIE;
}

void rvos_c_start(void)
{
    /* The boot loader copies the raw binary only; clear everything after the
       stacks before task frames or counters are read. */
    extern uint8_t _bss_start[], _bss_end[];
    for (uint8_t *p = _bss_start; p < _bss_end; ++p) *p = 0;
    /* FSBL may leave stale transfer metadata in this shared window. */
    for (unsigned i = 0; i < SG_MB_WORDS; ++i) mb[i] = 0;
    current = 0;
    switches = 0;
    heartbeat = 0;
    task_init(&tasks[0], task_a);
    task_init(&tasks[1], task_b);
    write_deadline(read_mtime() + RVOS_TIME_HZ / 2);
    next_deadline = read_mtime() + RVOS_TIME_HZ / 2;
    /* Put the first frame on the interrupt stack so the first mret leaves
       mscratch pointing at the same stack used by later timer traps. */
    extern uint8_t trap_stack_top[];
    __asm__ volatile ("csrw mscratch, %0" :: "r" (trap_stack_top));
    struct trap_frame *start = (struct trap_frame *)((uintptr_t)trap_stack_top - sizeof(struct trap_frame));
    *start = tasks[0].frame;
    mailbox_publish(SG_MAILBOX_RUNNING, 0, 0);
    /* mret restores MIE from MPIE, so interrupts stay off until the first
       task frame is actually running. */
    __asm__ volatile ("csrw mie, %0" :: "r" (MIE_MTIE) : "memory");
    rvos_restore(start);
}

struct trap_frame *rvos_trap_handler(struct trap_frame *frame)
{
    uint64_t cause;
    __asm__ volatile ("csrr %0, mcause" : "=r" (cause));
    tasks[current].frame = *frame;
    if (cause == (MCAUSE_INT | 7ULL)) {
        uint64_t now = read_mtime();
        uint64_t step = RVOS_TIME_HZ / 2;
        if (next_deadline <= now) next_deadline = now + step;
        else next_deadline += step;
        write_deadline(next_deadline);
        current ^= 1U;
        ++switches;
        ++heartbeat;
        mailbox_publish(SG_MAILBOX_RUNNING, 0, 0);
        *frame = tasks[current].frame;
        return frame;
    }
    mailbox_publish(SG_MAILBOX_FAULT, cause, frame->mepc);
    for (;;) __asm__ volatile ("wfi");
}
