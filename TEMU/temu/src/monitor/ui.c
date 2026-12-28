#include "monitor.h"
#include "watchpoint.h"
#include "expr.h"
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

	/* Frame console responses for the local GUI without echo or history. */
	if (getenv("TEMU_GUI")) {
		size_t capacity = 0;
		puts("@TEMU_READY");
		fflush(stdout);
		if (getline(&line_read, &capacity, stdin) < 0) {
			free(line_read);
			line_read = NULL;
		}
		return line_read;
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
	} else if (args && strcmp(args, "w") == 0) {
		list_watchpoints();
	} else {
		puts("Usage: info r|w");
	}
	return 0;
}

static int cmd_p(char *args) {
	bool ok;
	uint32_t value = expr(args, &ok);
	if (ok) printf("%u (0x%08x)\n", value, value);
	else puts("Invalid expression");
	return 0;
}

static int cmd_x(char *args) {
	char *end;
	uint32_t addr;
	if (!args || *args < '0' || *args > '9') goto usage;
	errno = 0;
	unsigned long n = strtoul(args, &end, 10);
	if (errno || !n || (*end != ' ' && *end != '\t')) goto usage;
	end += strspn(end, " \t");
	bool ok;
	addr = expr(end, &ok);
	if (!ok) goto usage;

	/* Check the entire scan before touching the two 64 KiB segments. */
	uint32_t phys = addr & 0x7fffffffu;
	const uint32_t limit = DEBUG_MEM_SIZE;
	if (phys >= limit || n > (limit - phys) / 4) {
		puts("Scan outside code/data memory");
		return 0;
	}
	for (uint32_t i = 0; i < n; i++) {
		printf("0x%08x: 0x%08x\n", addr + 4*i, mem_read(phys + 4*i, 4));
	}
	return 0;

usage:
	puts("Usage: x N EXPR");
	return 0;
}

static int cmd_w(char *args) {
	add_watchpoint(args);
	return 0;
}

static int cmd_d(char *args) {
	if (args && *args >= '0' && *args <= '9') {
		char *end;
		errno = 0;
		unsigned long id = strtoul(args, &end, 10);
		if (!errno && !*end && id <= UINT32_MAX) {
			delete_watchpoint(id);
			return 0;
		}
	}
	puts("Usage: d N");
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
	{ "info", "info r|w - Show registers or watchpoints", cmd_info },
	{ "w", "w EXPR - Stop when the value changes", cmd_w },
	{ "d", "d N - Delete watchpoint N", cmd_d },
	{ "p", "p EXPR - Evaluate a 32-bit expression", cmd_p },
	{ "x", "x N EXPR - Display N consecutive 4-byte words", cmd_x },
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
