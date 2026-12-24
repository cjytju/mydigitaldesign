#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <elf.h>

int main(int argc, char* argv[])
{
	FILE *in;
	FILE *out;

	if (argc != 3) return EXIT_FAILURE;
	int n;
	unsigned char mem[32];

	in = fopen(argv[1], "rb");
	if (!in) return EXIT_FAILURE;
    	out = fopen("inst_rom.coe","w");
	if (!out) return EXIT_FAILURE;

	fprintf(out, "memory_initialization_radix = 16;\n");
	fprintf(out, "memory_initialization_vector =\n");
	while(!feof(in)) {
	    if(fread(mem,1,4,in) == 4) 
	        fprintf(out, "%02x%02x%02x%02x\n", mem[0], mem[1], mem[2], mem[3]);
        }
	fclose(in);
	fclose(out);

    in = fopen(argv[2], "rb");
    if (!in) return EXIT_FAILURE;
    out = fopen("data_ram.coe","w");
	if (!out) return EXIT_FAILURE;

	fprintf(out, "memory_initialization_radix = 16;\n");
	fprintf(out, "memory_initialization_vector =\n");
	while(!feof(in)) {
	    n = fread(mem,1,4,in);
            int index;
	    if(n != 4) {
		for(index = 0; index < n; index++)
	        	fprintf(out, "%02x", mem[index]);
		break;
	     }
	    fprintf(out, "%02x%02x%02x%02x\n", mem[0], mem[1], mem[2],mem[3]);
        }
	fclose(in);
	fclose(out);

    return 0;
}
