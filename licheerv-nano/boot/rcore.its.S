#include "../common/layout.h"
/dts-v1/;
/ {
    description = "LicheeRV Nano - rCore AMP";
    #address-cells = <1>;
    images {
        kernel {
            description = "rCore RV64 S-mode Shell";
            data = /incbin/("rcore.bin");
            type = "kernel";
            arch = "riscv";
            /* bootm's RISC-V Linux ABI passes the hart ID and FDT in a0/a1. */
            os = "linux";
            compression = "none";
            load = <RCORE_BASE>;
            entry = <RCORE_BASE>;
            hash-1 { algo = "sha256"; };
        };
        fdt {
            description = "SG2002 - 254 MiB for C906B";
            data = /incbin/("nano.dtb");
            type = "flat_dt";
            arch = "riscv";
            compression = "none";
            hash-1 { algo = "sha256"; };
        };
    };
    configurations {
        default = "amp";
        amp {
            description = "rCore + RVOS";
            kernel = "kernel";
            fdt = "fdt";
        };
    };
};
