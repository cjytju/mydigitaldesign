#include "monitor.h"
#include "temu.h"

#include <errno.h>
#include <stdlib.h>
#include <readline/readline.h>
#include <readline/history.h>

void cpu_exec(uint32_t);

void display_reg();

/* We use the `readline' library to provide more flexibility to read from stdin. */
char* rl_gets() {
	static char *line_read = NULL;

	if (line_read) {
		free(line_read);
		line_read = NULL;
	}

	line_read = readline("(temu) ");

	if (line_read && *line_read) {
		add_history(line_read);
	}

	return line_read;
}

static int cmd_c(char *args) {
	cpu_exec(-1);
	return 0;
}

static int cmd_q(char *args) {
	return -1;
}

static int cmd_si(char *args) {
	uint32_t count = 1;
	if (args) {
		char *end;
		errno = 0;
		unsigned long n = strtoul(args, &end, 10);
		if (args[0] < '0' || args[0] > '9' || errno || *end || !n || n > UINT32_MAX) {
			puts("Usage: si [N] (positive decimal instruction count)");
			return 0;
		}
		count = (uint32_t)n;
	}
	cpu_exec(count);
	return 0;
}

static int cmd_info(char *args) {
	if (args && strcmp(args, "r") == 0) {
		display_reg();
	} else {
		puts("Usage: info r");
	}
	return 0;
}

/* Accept simple addresses until the full expression evaluator is ready. */
static bool scan_address(const char *s, uint32_t *address) {
	if (*s == '$') {
		if (strcmp(s, "$pc") == 0) {
			*address = cpu.pc;
			return true;
		}
		for (int i = 0; i < 32; i++) {
			if (strcmp(s, regfile[i]) == 0) {
				*address = reg_w(i);
				return true;
			}
		}
		return false;
	}
	if (*s < '0' || *s > '9') return false;
	char *end;
	errno = 0;
	int base = s[0] == '0' && (s[1] == 'x' || s[1] == 'X') ? 16 : 10;
	unsigned long value = strtoul(s, &end, base);
	if (errno || *end || value > UINT32_MAX) return false;
	*address = (uint32_t)value;
	return true;
}

static int cmd_x(char *args) {
	char *end;
	uint32_t addr;
	if (!args || *args < '0' || *args > '9') goto usage;
	errno = 0;
	unsigned long n = strtoul(args, &end, 10);
	if (errno || !n || (*end != ' ' && *end != '\t')) goto usage;
	end += strspn(end, " \t");
	if (!scan_address(end, &addr)) goto usage;

	/* Check the entire scan before touching the two 64 KiB segments. */
	uint32_t phys = addr & 0x7fffffffu;
	const uint32_t limit = 2u * 65536;
	if (phys >= limit || n > (limit - phys) / 4) {
		puts("Scan outside code/data memory");
		return 0;
	}
	for (uint32_t i = 0; i < n; i++) {
		printf("0x%08x: 0x%08x\n", addr + 4*i, mem_read(phys + 4*i, 4));
	}
	return 0;

usage:
	puts("Usage: x N ADDRESS (decimal, hex or register)");
	return 0;
}

static int cmd_help(char *args);

static struct {
	char *name;
	char *description;
	int (*handler) (char *);
} cmd_table [] = {
	{ "help", "Display informations about all supported commands", cmd_help },
	{ "c", "Continue the execution of the program", cmd_c },
	{ "si", "si [N] - Execute N instructions (default 1)", cmd_si },
	{ "info", "info r - Show the 32 registers and PC", cmd_info },
	{ "x", "x N ADDRESS - Display N consecutive 4-byte words", cmd_x },
	{ "q", "Exit TEMU", cmd_q }

	/* TODO: Add more commands */

};

#define NR_CMD (sizeof(cmd_table) / sizeof(cmd_table[0]))

static int cmd_help(char *args) {
	/* extract the first argument */
	char *arg = args;
	int i;

	if(arg == NULL) {
		/* no argument given */
		for(i = 0; i < NR_CMD; i ++) {
			printf("%s - %s\n", cmd_table[i].name, cmd_table[i].description);
		}
	}
	else {
		for(i = 0; i < NR_CMD; i ++) {
			if(strcmp(arg, cmd_table[i].name) == 0) {
				printf("%s - %s\n", cmd_table[i].name, cmd_table[i].description);
				return 0;
			}
		}
		printf("Unknown command '%s'\n", arg);
	}
	return 0;
}

void ui_mainloop() {
	while(1) {
		char *str = rl_gets();
		if (!str) { return; }
		const char *space = " \t\r\n";
		size_t len = strlen(str);
		while (len && strchr(space, str[len - 1])) {
			str[--len] = '\0';
		}
		char *cmd = strtok(str, space);
		if (!cmd) { continue; }

		/* Keep internal spaces for expression arguments. */
		char *args = cmd + strlen(cmd);
		if (args < str + len) {
			args++;
			args += strspn(args, space);
		} else {
			args = NULL;
		}

		int i;
		for(i = 0; i < NR_CMD; i ++) {
			if(strcmp(cmd, cmd_table[i].name) == 0) {
				if(cmd_table[i].handler(args) < 0) { return; }
				break;
			}
		}

		if(i == NR_CMD) { printf("Unknown command '%s'\n", cmd); }
	}
}
