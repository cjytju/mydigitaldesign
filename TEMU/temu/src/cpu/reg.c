#include "temu.h"
#include <stdlib.h>

CPU_state cpu;
static FILE *trace;

void open_trace(void) {
	trace = fopen("golden_trace.txt", "w");
	if (!trace) {
		perror("golden_trace.txt");
		exit(EXIT_FAILURE);
	}
}

void flush_trace(void) {
	if (fflush(trace) == EOF) {
		perror("golden_trace.txt");
		exit(EXIT_FAILURE);
	}
}

/* Record write events, including writes that leave the value unchanged.
 * cpu.pc is still the virtual PC of the instruction being executed. */
void write_gpr(unsigned index, uint32_t value) {
	if (index == R_ZERO) return;
	reg_w(index) = value;
	if (fprintf(trace, "reference: PC = 0x%08x, wb_rf_wnum = 0x%02x, wb_rf_wdata = 0x%08x\n",
	            cpu.pc, index, value) < 0) {
		perror("golden_trace.txt");
		exit(EXIT_FAILURE);
	}
}

const char *regfile[] = {"$zero", "$at", "$v0", "$v1", "$a0", "$a1", "$a2", "$a3", "$t0", "$t1", "$t2", "$t3", "$t4", "$t5", "$t6", "$t7", "$s0", "$s1", "$s2", "$s3", "$s4", "$s5", "$s6", "$s7", "$t8", "$t9", "$k0", "$k1", "$gp", "$sp", "$fp", "$ra"};

void display_reg() {
        int i;
        for(i = 0; i < 32; i ++) {
                printf("%s\t\t0x%08x\t\t%u\n", regfile[i], cpu.gpr[i]._32, cpu.gpr[i]._32);
        }

        printf("%s\t\t0x%08x\t\t%u\n", "$pc", cpu.pc, cpu.pc);
}

