# One process, private 2 MiB BSS. Each pass writes a different word pattern
# and verifies it in a separate sweep. Report every 64 KiB of verified RAM.
.section .text
.global _start
_start:
 li s0,0x11000
 li s1,0x211000
 li s2,0x5aa55000
 li s3,0x9e3779b9
 addi sp,sp,-32
 call now
 addi s4,a0,601
pass:
 mv t0,s0
 mv t1,s2
1:
 sw t1,0(t0)
 add t1,t1,s3
 addi t0,t0,4
 bne t0,s1,1b
 mv s5,s0
 mv s6,s2
chunk:
 li t0,65536
 add t0,t0,s5
2:
 lw t2,0(s5)
 bne t2,s6,fail
 add s6,s6,s3
 addi s5,s5,4
 bne s5,t0,2b
 la a1,ok
 srli t1,s5,16
 andi t1,t1,3
 add a1,a1,t1
 li a2,10
 sub a2,a2,t1
 call print
 bne s5,s1,chunk
 not s2,s2
 call now
 bltu a0,s4,pass
 la a1,done
 li a2,5
 call print
 li a0,0
 j exit
fail:
 la a1,bad
 li a2,5
 call print
 li a0,1
exit:
 li a7,93
 ecall
now:
 li a0,1
 mv a1,sp
 li a7,403
 ecall
 bnez a0,fail
 lw a0,0(sp)
 ret
print:
 li a0,1
 li a7,64
 ecall
 bne a0,a2,exit
 ret
ok: .ascii "...64K OK\n"
done: .ascii "PASS\n"
bad: .ascii "FAIL\n"
