#include "temu.h"
#include <stdlib.h>

#define ENTRY_START 0x80000000

char *exec_file;

void init_regex();
void init_wp_pool();
void init_ddr3();

FILE *log_fp = NULL;

static void init_log() {
	log_fp = fopen("log.txt", "w");
	Assert(log_fp, "Can not open 'log.txt'");
}

static void welcome() {
	printf("Welcome to TEMU!\nThe executable is %s.\nFor help, type \"help\"\n",
			exec_file);
}

void init_monitor(int argc, char *argv[]) {
	/* Perform some global initialization */

	/* Open the log file. */
	exec_file = argv[1];
	init_log();

	/* Compile the regular expressions. */
	init_regex();

	/* Initialize the watchpoint pool. */
	init_wp_pool();

	/* Display welcome message. */
	welcome();
}

enum { SEGMENT_SIZE = 64 * 1024 };

static void load_segment(const char *name, size_t offset, int is_code) {
    FILE *fp = fopen(name, "rb");
    if (!fp) {
        perror(name);
        exit(EXIT_FAILURE);
    }

    size_t size = fread(hw_mem + offset, 1, SEGMENT_SIZE, fp);
    int oversized = fgetc(fp) != EOF;
    int failed = ferror(fp);
    fclose(fp);

    if (failed || oversized || (is_code && (size == 0 || size % 4 != 0))) {
        fprintf(stderr, "Invalid segment: %s (limit 64 KiB, code must contain whole words)\n", name);
        exit(EXIT_FAILURE);
    }
}

static void load_entry(void) {
    /* The reset vector maps to physical 0, followed by data at 0x10000. */
    load_segment("inst.bin", 0, 1);
    load_segment("data.bin", SEGMENT_SIZE, 0);
}

void restart() {
	/* Perform some initialization to restart a program */

	/* Read the entry code into memory. */
	load_entry();

	/* Set the initial instruction pointer. */
	cpu.pc = ENTRY_START;

	/* Initialize DRAM. */
	init_ddr3();
}
