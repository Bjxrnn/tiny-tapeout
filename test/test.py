# SPDX-License-Identifier: Apache-2.0
#
# Tests for the 8-bit CPU. Each test loads a short program through the
# program-mode pins, lets the CPU run until it halts, and checks what it sent
# to the output pins.

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge

PROG = 0b01  # uio[0]: program mode
WR = 0b10    # uio[1]: write strobe

# Programs, as the bytes asm.py makes. 16 bytes max.
COUNT = [0x10, 0x00,   # MOV R0, #0
         0x14, 0x01,   # MOV R1, #1
         0x18, 0x05,   # MOV R2, #5
         0xD0,         # loop: OUT R0
         0x31,         # ADD R0, R1
         0xE2,         # CMP R0, R2
         0xB0, 0x0D,   # BEQ done
         0xA0, 0x06,   # B loop
         0xD0,         # done: OUT R0
         0xF0]         # HLT

ARITH = [0x10, 0xC8,   # MOV R0, #200
         0x14, 0x64,   # MOV R1, #100
         0x31,         # ADD R0, R1   (300 wraps to 44)
         0xD0,         # OUT R0
         0x41,         # SUB R0, R1   (44 - 100 wraps to 200)
         0xD0,         # OUT R0
         0xF0]         # HLT

LOGIC = [0x10, 0xCC,   # MOV R0, #0xCC
         0x14, 0xAA,   # MOV R1, #0xAA
         0x28,         # MOV R2, R0
         0x59,         # AND R2, R1
         0xD8,         # OUT R2
         0x28,         # MOV R2, R0
         0x69,         # ORR R2, R1
         0xD8,         # OUT R2
         0x28,         # MOV R2, R0
         0x79,         # EOR R2, R1
         0xD8,         # OUT R2
         0xF0]         # HLT

SHIFT = [0x10, 0x81,   # MOV R0, #0x81
         0x80,         # LSL R0
         0xD0,         # OUT R0
         0x90,         # LSR R0
         0xD0,         # OUT R0
         0x90,         # LSR R0
         0xD0,         # OUT R0
         0xF0]         # HLT

INPUT = [0xC0,         # IN R0
         0xD0,         # OUT R0
         0xF0]         # HLT


def branch_prog(second):
    """CMP 7 with `second`. Prints 2 if equal (branch taken), 1 if not."""
    return [0x10, 0x07,   # MOV R0, #7
            0x14, second, # MOV R1, #second
            0xE1,         # CMP R0, R1
            0xB0, 0x0B,   # BEQ eq
            0x18, 0x01,   # MOV R2, #1
            0xD8,         # OUT R2
            0xF0,         # HLT
            0x18, 0x02,   # eq: MOV R2, #2
            0xD8,         # OUT R2
            0xF0]         # HLT


def start_clock(dut):
    try:
        clock = Clock(dut.clk, 10, unit="us")
    except TypeError:  # older cocotb
        clock = Clock(dut.clk, 10, units="us")
    cocotb.start_soon(clock.start())


async def reset(dut):
    start_clock(dut)
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = PROG  # hold the CPU in program mode during reset
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 5)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 2)


async def load_program(dut, prog):
    """Send each byte: put it on ui_in, raise WR for 2 clocks, lower WR."""
    assert len(prog) <= 16
    dut.uio_in.value = PROG
    await ClockCycles(dut.clk, 2)
    for b in prog:
        dut.ui_in.value = b
        dut.uio_in.value = PROG | WR
        await ClockCycles(dut.clk, 2)
        dut.uio_in.value = PROG
        await ClockCycles(dut.clk, 2)
    dut.ui_in.value = 0


async def run(dut, max_cycles=500):
    """Leave program mode and run. Returns (list of output changes, halted)."""
    dut.uio_in.value = 0
    seen = []
    last = int(dut.uo_out.value)
    for _ in range(max_cycles):
        await FallingEdge(dut.clk)
        out = int(dut.uo_out.value)
        if out != last:
            seen.append(out)
            last = out
        if (int(dut.uio_out.value) >> 6) & 1:  # uio[6] = HALTED
            return seen, True
    return seen, False


@cocotb.test()
async def test_count(dut):
    dut._log.info("Count 0 to 5, then halt")
    await reset(dut)
    await load_program(dut, COUNT)
    seen, halted = await run(dut)
    assert halted, "CPU never halted"
    assert seen == [1, 2, 3, 4, 5], f"outputs were {seen}"
    # After HLT nothing should change
    await ClockCycles(dut.clk, 20)
    assert int(dut.uo_out.value) == 5


@cocotb.test()
async def test_arith(dut):
    dut._log.info("ADD and SUB wrap at 256")
    await reset(dut)
    await load_program(dut, ARITH)
    seen, halted = await run(dut)
    assert halted
    assert seen == [44, 200], f"outputs were {seen}"


@cocotb.test()
async def test_logic(dut):
    dut._log.info("MOV reg, AND, ORR, EOR")
    await reset(dut)
    await load_program(dut, LOGIC)
    seen, halted = await run(dut)
    assert halted
    assert seen == [0x88, 0xEE, 0x66], f"outputs were {[hex(x) for x in seen]}"


@cocotb.test()
async def test_shift(dut):
    dut._log.info("LSL and LSR")
    await reset(dut)
    await load_program(dut, SHIFT)
    seen, halted = await run(dut)
    assert halted
    assert seen == [0x02, 0x01, 0x00], f"outputs were {[hex(x) for x in seen]}"


@cocotb.test()
async def test_input(dut):
    dut._log.info("IN reads ui_in")
    await reset(dut)
    await load_program(dut, INPUT)
    dut.ui_in.value = 0x5A
    seen, halted = await run(dut)
    assert halted
    assert seen == [0x5A], f"outputs were {seen}"


@cocotb.test()
async def test_branch(dut):
    dut._log.info("BEQ taken and not taken")
    await reset(dut)

    await load_program(dut, branch_prog(7))
    seen, halted = await run(dut)
    assert halted and seen == [2], f"equal case gave {seen}"

    await load_program(dut, branch_prog(8))
    seen, halted = await run(dut)
    assert halted and seen == [1], f"not-equal case gave {seen}"


@cocotb.test()
async def test_restart(dut):
    dut._log.info("A PROG pulse restarts the program without reloading it")
    await reset(dut)
    await load_program(dut, COUNT)
    seen, halted = await run(dut)
    assert halted and seen == [1, 2, 3, 4, 5]

    dut.uio_in.value = PROG   # enter program mode, send no WR
    await ClockCycles(dut.clk, 3)
    assert int(dut.uo_out.value) == 0, "output should clear in program mode"
    seen, halted = await run(dut)
    assert halted and seen == [1, 2, 3, 4, 5], f"second run gave {seen}"
