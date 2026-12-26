#ifndef __WATCHPOINT_H__
#define __WATCHPOINT_H__

#include "common.h"

typedef struct watchpoint {
	int NO;
	struct watchpoint *next;

	char *text;
	uint32_t value;
	bool valid;
} WP;

void init_wp_pool(void);
void add_watchpoint(const char *text);
void list_watchpoints(void);
void delete_watchpoint(unsigned id);
bool check_watchpoints(void);

#endif
