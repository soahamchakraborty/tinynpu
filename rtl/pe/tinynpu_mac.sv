// tinynpu_mac.sv — Signed INT8 x INT8 MAC unit with a 32-bit accumulator.
// Spec: docs/specifications/tinynpu_mac.md (APPROVED 2026-12-27).
// Status: Verified (simulation) — Verilator 5.054 lint clean; cocotb 2.1.0 directed,
//          500-step seeded randomized, and opt-in INT32 wraparound tests pass.
// Author: AI-assisted draft for project owner review; no external code copied.
// Attribution: implements the signed MAC operation described in
// ARCHITECTURE.md §6-§7 (systolic-array concept: Kung 1982).

`default_nettype none

module tinynpu_mac (
    input  wire               clk_i,
    input  wire               rst_n_i,
    input  wire               acc_clear_i,
    input  wire signed [7:0]  a_i,
    input  wire signed [7:0]  b_i,
    output logic signed [31:0] acc_o
);

    localparam DATA_W    = 8;
    localparam PRODUCT_W = 2 * DATA_W;
    localparam ACC_W     = 32;

    // Explicit signed multiply. Exact product range is [-16256, +16384],
    // which fits in 16 signed bits without truncation (spec §2, §5).
    logic signed [PRODUCT_W-1:0] product_s;
    assign product_s = $signed(a_i) * $signed(b_i);

    // Sign-extend the 16-bit product to 32 bits before adding. Concatenation
    // is unsigned in SystemVerilog, so $signed() is required to keep the
    // addition signed; mixing signed and unsigned operands makes an
    // expression unsigned (spec §1, ARCHITECTURE.md §7).
    logic signed [ACC_W-1:0] product_ext_s;
    assign product_ext_s = $signed({{(ACC_W-PRODUCT_W){product_s[PRODUCT_W-1]}},
                                    product_s});

    logic signed [ACC_W-1:0] acc_q;
    logic signed [ACC_W-1:0] acc_d;
    assign acc_d = acc_q + product_ext_s;

    // Priority: synchronous active-low reset > accumulator clear > accumulate.
    // Clear suppresses the product in the same cycle (spec §3-§4).
    always_ff @(posedge clk_i) begin
        if (!rst_n_i) begin
            acc_q <= {ACC_W{1'b0}};
        end else if (acc_clear_i) begin
            acc_q <= {ACC_W{1'b0}};
        end else begin
            acc_q <= acc_d;
        end
    end

    assign acc_o = acc_q;

endmodule

`default_nettype wire
