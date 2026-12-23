#include "helper.h"
#include "special.h"
#include "monitor.h"
#include "reg.h"

extern uint32_t instr;
extern char assembly[80];

/* decode I-type instrucion with unsigned immediate */
static void decode_imm_type(uint32_t instr) {

	op_src1->type = OP_TYPE_REG;
	op_src1->reg = (instr & RS_MASK) >> (RT_SIZE + IMM_SIZE);
	op_src1->val = reg_w(op_src1->reg);
	
	op_src2->type = OP_TYPE_IMM;
	op_src2->imm = instr & IMM_MASK;
	op_src2->val = op_src2->imm;

	op_dest->type = OP_TYPE_REG;
	op_dest->reg = (instr & RT_MASK) >> (IMM_SIZE);
}

make_helper(lui) {

	decode_imm_type(instr);
	write_gpr(op_dest->reg, (op_src2->val << 16));
	sprintf(assembly, "lui   %s,   0x%04x", REG_NAME(op_dest->reg), op_src2->imm);
}

make_helper(ori) {
	decode_imm_type(instr);
	write_gpr(op_dest->reg, op_src1->val | op_src2->val);
	sprintf(assembly, "ori   %s,   %s,   0x%04x",
		REG_NAME(op_dest->reg), REG_NAME(op_src1->reg), op_src2->imm);
}

make_helper(andi) {
	decode_imm_type(instr);
	write_gpr(op_dest->reg, op_src1->val & op_src2->val);
	sprintf(assembly, "andi   %s,   %s,   0x%04x",
		REG_NAME(op_dest->reg), REG_NAME(op_src1->reg), op_src2->imm);
}

make_helper(addiu) {
	decode_imm_type(instr);
	/* Sign-extend before unsigned addition so overflow wraps at 32 bits. */
	int32_t offset = (int16_t)op_src2->imm;
	op_src2->val = (uint32_t)offset;
	write_gpr(op_dest->reg, op_src1->val + op_src2->val);
	sprintf(assembly, "addiu %s,   %s,   %d",
		REG_NAME(op_dest->reg), REG_NAME(op_src1->reg), offset);
}

static uint32_t memory_address(const char *name) {
	decode_imm_type(instr);
	int32_t offset = (int16_t)op_src2->imm;
	sprintf(assembly, "%s    %s,   %d(%s)", name, REG_NAME(op_dest->reg),
		offset, REG_NAME(op_src1->reg));
	return (op_src1->val + (uint32_t)offset) & 0x7fffffffu;
}

make_helper(lw) {
	uint32_t addr = memory_address("lw");
	write_gpr(op_dest->reg, mem_read(addr, 4));
}

make_helper(sw) {
	uint32_t addr = memory_address("sw");
	mem_write(addr, 4, reg_w(op_dest->reg));
}

make_helper(lb) {
	uint32_t addr = memory_address("lb");
	write_gpr(op_dest->reg, (uint32_t)(int8_t)mem_read(addr, 1));
}

make_helper(sb) {
	uint32_t addr = memory_address("sb");
	mem_write(addr, 1, reg_w(op_dest->reg) & 0xffu);
}

/* MiniMIPS32_Lite: offset is relative to the instruction after the branch. */
static void branch(const char *name, bool taken, bool compare_zero) {
	int32_t offset = (int16_t)(instr & IMM_MASK);
	uint32_t target = cpu.pc + 4u + (uint32_t)(offset * 4);
	if (taken) {
		cpu.next_pc = target;
	}
	if (compare_zero) {
		sprintf(assembly, "%s  %s, 0x%08x", name, REG_NAME(op_src1->reg), target);
	} else {
		sprintf(assembly, "%s   %s, %s, 0x%08x", name,
			REG_NAME(op_src1->reg), REG_NAME(op_src2->reg), target);
	}
}

static void decode_branch(void) {
	decode_imm_type(instr);
	op_src2->type = OP_TYPE_REG;
	op_src2->reg = op_dest->reg;
	op_src2->val = reg_w(op_src2->reg);
}

make_helper(beq) {
	decode_branch();
	branch("beq", op_src1->val == op_src2->val, false);
}

make_helper(bne) {
	decode_branch();
	branch("bne", op_src1->val != op_src2->val, false);
}

make_helper(blez) {
	decode_branch();
	if (op_src2->reg != R_ZERO) {
		inv(pc);
		return;
	}
	branch("blez", (int32_t)op_src1->val <= 0, true);
}
