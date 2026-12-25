// check_model CNF MODEL: exits with 0 if the model satisfies the formula, with 1 if it doesn't, with 2 on bad input.
// MODEL holds a solver's output. Literals come from lines that start with "v ", or after "SAT" in MiniSat's format.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int fail(const char *what) { fprintf(stderr, "check_model: %s\n", what); return 2; }

int main(int argc, char **argv) {
    if (argc != 3) return fail("usage: check_model CNF MODEL");
    FILE *cnf = fopen(argv[1], "r"), *model = fopen(argv[2], "r");
    if (!cnf || !model) return fail("cannot open a file");

    int c;
    long variables, clauses;
    while ((c = getc(cnf)) == 'c') while ((c = getc(cnf)) != '\n') if (c == EOF) return fail("no header");
    ungetc(c, cnf);
    if (fscanf(cnf, "p cnf %ld %ld", &variables, &clauses) != 2) return fail("no header");
    signed char *value = calloc(variables + 1, 1);
    if (!value) return fail("out of memory");

    char *line = NULL;
    size_t room = 0;
    int minisat = 0;
    while (getline(&line, &room, model) > 0) {
        char *at = line;
        if (!strncmp(line, "SAT", 3)) { minisat = 1; continue; }
        if (line[0] == 'v' && line[1] == ' ') at = line + 2;
        else if (!minisat) continue;
        for (char *end;; at = end) {
            long lit = strtol(at, &end, 10);
            if (end == at || lit == 0) break;
            long var = labs(lit);
            if (var > variables) continue;
            if (value[var] && value[var] != (lit > 0 ? 1 : -1)) { puts("a variable has both values"); return 1; }
            value[var] = lit > 0 ? 1 : -1;
        }
    }

    long lit, seen = 0, satisfied = 0;
    for (;;) {
        int got = fscanf(cnf, "%ld", &lit);
        if (got == EOF) break;
        if (got != 1) { // A comment between clauses, or the '%' that ends some old files.
            c = getc(cnf);
            if (c != 'c') break;
            while ((c = getc(cnf)) != '\n' && c != EOF) {}
            continue;
        }
        if (labs(lit) > variables) return fail("a variable is out of range");
        if (lit) { satisfied |= value[labs(lit)] == (lit > 0 ? 1 : -1); continue; }
        seen++;
        if (!satisfied) { printf("clause %ld is not satisfied\n", seen); return 1; }
        satisfied = 0;
    }
    if (seen != clauses) return fail("the header has another number of clauses");
    return 0;
}
