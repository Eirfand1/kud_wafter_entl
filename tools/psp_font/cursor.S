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

/* The text renderer emits two 24-byte vertices per sprite. a0 points
 * to the bottom right vertex. The original V store ran in the delay slot.
 * Keep linear filtering inside the 18x18 glyph, including at high internal
 * resolution. Only the observed 256x512 text atlas uses these UV units. */
.macro inset lo, hi, bits
    lui $v0,\bits
    mtc1 $v0,$f13
    lwc1 $f12,\lo($a0)
    add.s $f12,$f12,$f13
    swc1 $f12,\lo($a0)
    lwc1 $f12,\hi($a0)
    sub.s $f12,$f12,$f13
    swc1 $f12,\hi($a0)
.endm
.global nunito_uv
nunito_uv:
    addiu $sp,$sp,-16
    sw $v0,0($sp)
    swc1 $f12,4($sp)
    swc1 $f13,8($sp)
    lw $v0,0x2c($s4)
    xori $v0,$v0,256
    bnez $v0,2f
    xori $v0,$a2,256
    bnez $v0,2f
    lw $v0,0x34($s4)
    xori $v0,$v0,2
    bnez $v0,2f
    xori $v0,$t0,18
    bnez $v0,2f
    nop
    inset -24,0,0x3b00  /* 0.5 / 256 */
    /* The generated Latin tiles have two transparent guard rows. Keep
     * the original vertical extent on stock Japanese and punctuation. */
    lhu $v0,-12($s0)
    addiu $v0,$v0,0x7db1
    andi $v0,$v0,0xffff
    sltiu $v0,$v0,76
    beqz $v0,3f
    nop
    inset -20,4,0x3b00  /* 1 / 512 */
    b 4f
    nop
3:  inset -20,4,0x3a80  /* 0.5 / 512 */
    inset -8,16,0x3ee0
4:
    /* Allow for subpixel rounding at high resolutions. */
    inset -12,12,0x3ee0 /* 7/16 screen pixel */
    /* s0 already points to the next 48-byte record. Tighten only 15px
     * dialogue, including punctuation. Leave the first line anchored and
     * skip compact rows, names and coordinates outside a three-line box. */
    lw $v0,-32($s0)      /* height */
    xori $v0,$v0,15
    bnez $v0,2f
    lw $v0,-40($s0)      /* relative y */
    addiu $v0,$v0,-18
    sltiu $v0,$v0,14
    bnez $v0,5f
    lui $v0,0x3f80       /* second row: 1px */
    lw $v0,-40($s0)
    addiu $v0,$v0,-36
    sltiu $v0,$v0,27
    beqz $v0,2f
    lui $v0,0x4000       /* third row: 2px */
5:  mtc1 $v0,$f13
    lwc1 $f12,-8($a0)
    sub.s $f12,$f12,$f13
    swc1 $f12,-8($a0)
    lwc1 $f12,16($a0)
    sub.s $f12,$f12,$f13
    swc1 $f12,16($a0)
2:  lw $v0,0($sp)
    lwc1 $f12,4($sp)
    lwc1 $f13,8($sp)
    addiu $sp,$sp,16
    lui $a0,0x0889
    ori $a0,$a0,0x36f8
    jr $a0
    lhu $a0,0x24($s0)
