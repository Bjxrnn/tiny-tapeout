<!---
This file is used to generate your project datasheet.
-->

## How it works

A small multi-cycle CPU. It has four 8-bit registers (R0 to R3), 16 bytes of
program memory, a zero flag and 16 instructions. It has no pipeline, no stack
and no RAM.

Each instruction is one byte: the top 4 bits are the opcode, bits 3 to 2 pick
the destination register and bits 1 to 0 pick the source register. MOV with a
number, B and BEQ use a second byte for the number or jump address.

| Opcode | Instruction | What it does |
|---|---|---|
| 0 | NOP | nothing |
| 1 | MOV Rd, #imm | Rd = imm (2 bytes) |
| 2 | MOV Rd, Rs | Rd = Rs |
| 3 to 7 | ADD, SUB, AND, ORR, EOR | Rd = Rd op Rs, sets zero flag |
| 8, 9 | LSL, LSR | shift Rd by 1, sets zero flag |
| A | B addr | jump (2 bytes) |
| B | BEQ addr | jump if zero flag set (2 bytes) |
| C | IN Rd | Rd = ui_in |
| D | OUT Rd | uo_out = Rd |
| E | CMP Rd, Rs | sets zero flag from Rd - Rs |
| F | HLT | stop |

An instruction takes 2 clock cycles, or 3 if it has a second byte.

## How to test

1. Hold PROG (uio[0]) high and pulse reset. The CPU is held in reset.
2. For each program byte: put it on ui_in, raise WR (uio[1]) for at least one
   clock edge, then lower WR. Bytes go to addresses 0, 1, 2 and so on.
3. Lower PROG. The CPU starts at address 0.
4. Read uo_out. The program counter is on uio[5:2] and uio[6] goes high when
   the CPU halts.

To run the same program again, pulse PROG high and low without sending WR.

Program memory holds at most 16 bytes. The assembler (asm.py) turns assembly
into the bytes to send.

## External hardware

None needed. The demo board's 7-segment display shows uo_out as segment bits.
