/* Physical addresses, exclusive ends.  Included by cpp, the linker scripts
 * and the firmware build; mirrored by the constants in the two kernels. */
#define DRAM_BASE       0x80000000
#define RCORE_BASE      0x80200000
#define RCORE_END       0x80260000
#define FIT_BASE        0x81000000
#define RVOS_BASE       0x8fe00000
#define DRAM_END        0x90000000
#define SG_TIME_HZ      25000000
#define SG_MAILBOX      0x01900400
#define SG_MTIMECMP     0x74004000
#define VIRT_MAILBOX    0x84000400
#define VIRT_MTIMECMP   0x02004000
#define VIRT_TIME_HZ    10000000
