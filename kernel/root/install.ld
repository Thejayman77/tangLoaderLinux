ENTRY(_start)
SECTIONS {
    . = 0x40000000;
    .text : { *(.start) *(.text*) *(.rodata*) *(.srodata*) }
    .payload ALIGN(4) : { blocks = .; *(.payload) blocks_end = .; }
    ASSERT(. <= 0x40770000, "installer exceeds SDRAM (64 KiB stack reserved)")
}
