# cocotb regression for tinynpu_mac.
# Run from this directory or with `make -C <this-dir>`; CURDIR avoids the
# inherited-PWD pitfall found in the Week 1 smoke test.
SIM = verilator
TOPLEVEL_LANG = verilog
VERILOG_SOURCES = $(CURDIR)/../../rtl/pe/tinynpu_mac.sv
COCOTB_TOPLEVEL = tinynpu_mac
COCOTB_TEST_MODULES = test_tinynpu_mac
EXTRA_ARGS += --trace --trace-structs

include $(shell cocotb-config --makefiles)/Makefile.sim
