/* Entry at 0887dc04. The parser has just calculated the stock X in a0.
 * Preserve live caller registers across the integer-only metrics function.
 * Resume both sides of the original branch with a0 = ASCII space. */
.set noreorder
.text
.global nunito_cursor
nunito_cursor:
    addiu $sp,$sp,-96
    sw $ra,92($sp)
    sw $v0,88($sp)
    sw $v1,84($sp)
    sw $a1,80($sp)
    sw $a2,76($sp)
    sw $a3,72($sp)
    sw $t0,68($sp)
    sw $t1,64($sp)
    sw $t2,60($sp)
    sw $t3,56($sp)
    sw $t4,52($sp)
    sw $t5,48($sp)
    sw $t6,44($sp)
    sw $t7,40($sp)
    sw $t8,36($sp)
    sw $t9,32($sp)
    mfhi $t0
    mflo $t1
    sw $t0,28($sp)
    sw $t1,24($sp)
    jal nunito_advance
    move $a1,$fp
    sw $v0,0x94($fp)
    lw $t0,28($sp)
    lw $t1,24($sp)
    mthi $t0
    mtlo $t1
    lw $ra,92($sp)
    lw $v0,88($sp)
    lw $v1,84($sp)
    lw $a1,80($sp)
    lw $a2,76($sp)
    lw $a3,72($sp)
    lw $t0,68($sp)
    lw $t1,64($sp)
    lw $t2,60($sp)
    lw $t3,56($sp)
    lw $t4,52($sp)
    lw $t5,48($sp)
    lw $t6,44($sp)
    lw $t7,40($sp)
    lw $t8,36($sp)
    lw $t9,32($sp)
    addiu $sp,$sp,96
    lui $a0,0x0887
    beqz $s4,1f
    ori $a0,$a0,0xdc20
    addiu $a0,$a0,-16
1:  jr $a0
    li $a0,0x20
