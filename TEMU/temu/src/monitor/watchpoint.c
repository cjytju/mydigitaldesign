#include "watchpoint.h"
#include "expr.h"
#include <stdlib.h>

#define NR_WP 32

static WP wp_pool[NR_WP];
static WP *head, *free_;

void init_wp_pool(void) {
	int i;
	for(i = 0; i < NR_WP; i ++) {
		wp_pool[i].NO = i;
		wp_pool[i].next = &wp_pool[i + 1];
	}
	wp_pool[NR_WP - 1].next = NULL;

	head = NULL;
	free_ = wp_pool;
}

void add_watchpoint(const char *text) {
	bool ok;
	uint32_t value = expr(text, &ok);
	if (!ok) {
		puts("Invalid watch expression");
		return;
	}
	if (!free_) {
		puts("Watchpoint pool full");
		return;
	}
	char *copy = strdup(text);
	if (!copy) {
		puts("Cannot allocate watch expression");
		return;
	}
	WP *wp = free_;
	free_ = wp->next;
	wp->text = copy;
	wp->value = value;
	wp->valid = true;
	wp->next = head;
	head = wp;
	printf("Watchpoint %d: %s = 0x%08x\n", wp->NO, text, value);
}

void delete_watchpoint(unsigned id) {
	WP **link = &head;
	while (*link && (*link)->NO != id) link = &(*link)->next;
	if (!*link) {
		printf("No watchpoint %u\n", id);
		return;
	}
	WP *wp = *link;
	*link = wp->next;
	free(wp->text);
	wp->text = NULL;
	wp->next = free_;
	free_ = wp;
	printf("Deleted watchpoint %u\n", id);
}

void list_watchpoints(void) {
	if (!head) puts("No watchpoints");
	for (WP *wp = head; wp; wp = wp->next) {
		printf("%d\t%s\t", wp->NO, wp->text);
		if (wp->valid) printf("0x%08x\n", wp->value);
		else puts("unavailable");
	}
}

bool check_watchpoints(void) {
	bool stop = false;
	/* Refresh every baseline, even if an earlier watchpoint already fired. */
	for (WP *wp = head; wp; wp = wp->next) {
		bool ok;
		uint32_t value = expr(wp->text, &ok);
		if (ok == wp->valid && (!ok || value == wp->value)) continue;
		printf("Watchpoint %d triggered: %s\n", wp->NO, wp->text);
		if (wp->valid) printf("Old value = 0x%08x\n", wp->value);
		else puts("Old value unavailable");
		if (ok) printf("New value = 0x%08x\n", value);
		else puts("New value unavailable");
		wp->valid = ok;
		wp->value = value;
		stop = true;
	}
	return stop;
}
