#include "trap.h"
    .set noreorder
    .set noat
    .text
    .globl main
main:
    lui   $s0, 0x8001
    ori   $t0, $zero, 0x80
    addiu $t1, $zero, -1
    andi  $t2, $t1, 15
    or    $t3, $t0, $t2
    xor   $t4, $t3, $t0
    addu  $t5, $t4, $t2
    slt   $t6, $t1, $zero
    sll   $t7, $t0, 1
    srlv  $s1, $t7, $t6
    sw    $s1, 0($s0)
    sb    $t1, 1($s0)
    lw    $s2, 0($s0)
    lb    $s3, 0($s0)
    # Poison writes distinguish immediate branches from delay slots.
    beq   $s1, $t0, equal
    ori   $v0, $zero, 1
equal:
    bne   $s2, $s1, different
    ori   $v0, $zero, 2
different:
    blez  $s3, done
    ori   $v0, $zero, 3
done:
    ori   $v0, $zero, 42
    HIT_GOOD_TRAP
