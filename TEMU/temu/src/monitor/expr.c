#include "temu.h"
#include "expr.h"
#include <ctype.h>
#include <errno.h>
#include <stdlib.h>

typedef struct {
	const char *cur;
	bool ok;
} Parser;

static void spaces(Parser *p) {
	while (isspace((unsigned char)*p->cur)) p->cur++;
}

static uint32_t fail(Parser *p) {
	p->ok = false;
	return 0;
}

static uint32_t parse(Parser *, unsigned, unsigned, bool);

static uint32_t operand(Parser *p, unsigned depth, bool run) {
	spaces(p);
	char c = *p->cur;
	if (c == '(') {
		p->cur++;
		uint32_t value = parse(p, 1, depth + 1, run);
		spaces(p);
		if (!p->ok || *p->cur != ')') return fail(p);
		p->cur++;
		return value;
	}
	if (c == '-' || c == '+' || c == '!' || c == '*') {
		p->cur++;
		uint32_t v = parse(p, 7, depth + 1, run);
		if (!run || !p->ok) return 0;
		if (c == '-') return 0u - v;
		if (c == '+') return v;
		if (c == '!') return !v;
		uint32_t addr = v & 0x7fffffffu;
		if (addr > DEBUG_MEM_SIZE - 4) return fail(p);
		return mem_read(addr, 4);
	}
	if (c == '$') {
		const char *name = p->cur++;
		while (isalnum((unsigned char)*p->cur)) p->cur++;
		size_t len = p->cur - name;
		if (len == 3 && !strncmp(name, "$pc", len)) return cpu.pc;
		for (int i = 0; i < 32; i++) {
			if (strlen(regfile[i]) == len && !strncmp(name, regfile[i], len))
				return reg_w(i);
		}
		return fail(p);
	}
	if (!isdigit((unsigned char)c)) return fail(p);
	int base = c == '0' && (p->cur[1] == 'x' || p->cur[1] == 'X') ? 16 : 10;
	char *end;
	errno = 0;
	unsigned long value = strtoul(p->cur, &end, base);
	if (errno || value > UINT32_MAX) return fail(p);
	p->cur = end;
	return (uint32_t)value;
}

enum { LOG_OR = 256, LOG_AND, EQ, NE, LE, GE };
static const struct {
	const char *text;
	int op;
	unsigned precedence;
} ops[] = {
	{"||", LOG_OR, 1}, {"&&", LOG_AND, 2}, {"==", EQ, 3}, {"!=", NE, 3},
	{"<=", LE, 4}, {">=", GE, 4}, {"<", '<', 4}, {">", '>', 4},
	{"+", '+', 5}, {"-", '-', 5}, {"*", '*', 6}, {"/", '/', 6}
};

/* Raising the minimum precedence on the right makes equal operators
 * left-associative. Short-circuited operands still need valid syntax. */
static uint32_t parse(Parser *p, unsigned min_prec, unsigned depth, bool run) {
	if (depth > 128) return fail(p);
	uint32_t lhs = operand(p, depth, run);
	while (p->ok) {
		spaces(p);
		size_t i;
		for (i = 0; i < sizeof(ops)/sizeof(ops[0]); i++) {
			if (!strncmp(p->cur, ops[i].text, strlen(ops[i].text))) break;
		}
		if (i == sizeof(ops)/sizeof(ops[0]) || ops[i].precedence < min_prec) break;
		int op = ops[i].op;
		p->cur += strlen(ops[i].text);
		bool skip = (op == LOG_AND && !lhs) || (op == LOG_OR && lhs);
		uint32_t rhs = parse(p, ops[i].precedence + 1, depth + 1, run && !skip);
		if (!run || !p->ok) continue;
		switch (op) {
		case LOG_OR:  lhs = lhs || rhs; break;
		case LOG_AND: lhs = lhs && rhs; break;
		case EQ: lhs = lhs == rhs; break;
		case NE: lhs = lhs != rhs; break;
		case LE: lhs = lhs <= rhs; break;
		case GE: lhs = lhs >= rhs; break;
		case '<': lhs = lhs < rhs; break;
		case '>': lhs = lhs > rhs; break;
		case '+': lhs += rhs; break;
		case '-': lhs -= rhs; break;
		case '*': lhs *= rhs; break;
		case '/':
			if (!rhs) return fail(p);
			lhs /= rhs;
			break;
		}
	}
	return lhs;
}

uint32_t expr(const char *text, bool *success) {
	Parser p = { text ? text : "", true };
	uint32_t result = parse(&p, 1, 0, true);
	*success = p.ok && !*p.cur;
	return *success ? result : 0;
}
