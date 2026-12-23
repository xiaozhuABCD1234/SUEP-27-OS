/* Shared 32-bit mailbox ABI.  Every field is accessed as a little-endian
 * uint32_t word so that the C906L and C906B never need a 64-bit atomic load. */
#ifndef LICHEERV_NANO_MAILBOX_H
#define LICHEERV_NANO_MAILBOX_H

#define SG_MAILBOX_MAGIC       0x4c4e414dU /* "LNAM" */
#define SG_MAILBOX_VERSION     1U
#define SG_MAILBOX_STARTING    0U
#define SG_MAILBOX_RUNNING     1U
#define SG_MAILBOX_FAULT       2U
#define SG_MAILBOX_OFFLINE     3U

#define SG_MB_MAGIC             0U
#define SG_MB_VERSION           1U
#define SG_MB_SEQUENCE          2U
#define SG_MB_STATE             3U
#define SG_MB_HEARTBEAT         4U
#define SG_MB_CURRENT           5U
#define SG_MB_TASK_A            6U
#define SG_MB_TASK_B            7U
#define SG_MB_SWITCHES          8U
#define SG_MB_MCAUSE            9U
#define SG_MB_MEPC              10U
#define SG_MB_FLAGS             11U
#define SG_MB_WORDS             16U

/* Bit 0 of SG_MB_FLAGS is set by rCore when a RUNNING snapshot stops
 * publishing a new sequence for too long. */
#define SG_MB_FLAG_STALE        1U

#endif
