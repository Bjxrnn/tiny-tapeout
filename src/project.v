`default_nettype none

// Tiny 8-bit CPU for Tiny Tapeout
// 4 registers (R0-R3), 16 bytes of program memory, 16 instructions.
//
// Pins
//   ui_in[7:0]   : input data (read by IN, also the byte to load in program mode)
//   uo_out[7:0]  : output register (written by OUT)
//   uio_in[0]    : PROG  (1 = program mode, CPU held in reset)
//   uio_in[1]    : WR    (in program mode, a rising edge stores ui_in at the next address)
//   uio_out[6]   : HALTED
//   uio_out[5:2] : program counter
//
// Instruction format (1 byte): [7:4] opcode, [3:2] rd, [1:0] rs
// LDI, JMP and JZ are 2 bytes: the second byte is the immediate or the jump address.

module tt_um_bjornlim_cpu8 (
    input  wire [7:0] ui_in,
    output wire [7:0] uo_out,
    input  wire [7:0] uio_in,
    output wire [7:0] uio_out,
    output wire [7:0] uio_oe,
    input  wire       ena,
    input  wire       clk,
    input  wire       rst_n
);

    // opcodes
    localparam NOP = 4'h0, LDI = 4'h1, MOV = 4'h2, ADD = 4'h3,
               SUB = 4'h4, AND_ = 4'h5, OR_ = 4'h6, XOR_ = 4'h7,
               SHL = 4'h8, SHR = 4'h9, JMP = 4'hA, JZ = 4'hB,
               IN_ = 4'hC, OUT_ = 4'hD, CMP = 4'hE, HLT = 4'hF;

    // states
    localparam S_FETCH = 2'd0, S_EXEC = 2'd1, S_IMM = 2'd2;

    wire prog = uio_in[0];
    wire wr   = uio_in[1];

    // program memory
    reg [7:0] mem [0:15];
    reg [3:0] waddr;
    reg       wr_prev;

    // cpu state
    reg [7:0] regs [0:3];
    reg [3:0] pc;
    reg [7:0] ir;
    reg [1:0] state;
    reg       zero;
    reg       halted;
    reg [7:0] out_reg;

    wire [3:0] opcode = ir[7:4];
    wire [1:0] rd     = ir[3:2];
    wire [1:0] rs     = ir[1:0];

    wire [7:0] a = regs[rd];
    wire [7:0] b = regs[rs];
    wire [7:0] mem_out = mem[pc];

    // ALU
    reg [7:0] alu;
    always @(*) begin
        case (opcode)
            ADD:     alu = a + b;
            SUB:     alu = a - b;
            CMP:     alu = a - b;
            AND_:    alu = a & b;
            OR_:     alu = a | b;
            XOR_:    alu = a ^ b;
            SHL:     alu = {a[6:0], 1'b0};
            SHR:     alu = {1'b0, a[7:1]};
            default: alu = 8'h00;
        endcase
    end

    wire alu_op = (opcode == ADD) || (opcode == SUB) || (opcode == AND_) ||
                  (opcode == OR_) || (opcode == XOR_) || (opcode == SHL) ||
                  (opcode == SHR);

    // program memory write (only in program mode)
    always @(posedge clk) begin
        wr_prev <= wr;
        if (!rst_n || !prog) begin
            waddr <= 4'd0;
        end else if (wr && !wr_prev) begin
            mem[waddr] <= ui_in;
            waddr      <= waddr + 4'd1;
        end
    end

    // cpu
    always @(posedge clk) begin
        if (!rst_n || prog) begin
            pc      <= 4'd0;
            ir      <= 8'h00;
            state   <= S_FETCH;
            zero    <= 1'b0;
            halted  <= 1'b0;
            out_reg <= 8'h00;
            regs[0] <= 8'h00;
            regs[1] <= 8'h00;
            regs[2] <= 8'h00;
            regs[3] <= 8'h00;
        end else if (!halted) begin
            case (state)
                S_FETCH: begin
                    ir    <= mem_out;
                    pc    <= pc + 4'd1;
                    state <= S_EXEC;
                end

                S_EXEC: begin
                    state <= S_FETCH;
                    case (opcode)
                        LDI, JMP, JZ: state <= S_IMM;
                        MOV:  regs[rd] <= b;
                        IN_:  regs[rd] <= ui_in;
                        OUT_: out_reg  <= a;
                        CMP:  zero     <= (alu == 8'h00);
                        HLT:  halted   <= 1'b1;
                        default: ;
                    endcase
                    if (alu_op) begin
                        regs[rd] <= alu;
                        zero     <= (alu == 8'h00);
                    end
                end

                S_IMM: begin
                    pc    <= pc + 4'd1;
                    state <= S_FETCH;
                    case (opcode)
                        LDI: regs[rd] <= mem_out;
                        JMP: pc       <= mem_out[3:0];
                        JZ:  if (zero) pc <= mem_out[3:0];
                        default: ;
                    endcase
                end

                default: state <= S_FETCH;
            endcase
        end
    end

    assign uo_out  = out_reg;
    assign uio_out = {1'b0, halted, pc, 2'b00};
    assign uio_oe  = 8'b1111_1100;

    wire _unused = &{ena, uio_in[7:2], 1'b0};

endmodule
