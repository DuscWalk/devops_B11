#include <stdio.h>
extern const char *luaL_buildstamp(void);
int main(void) { return puts(luaL_buildstamp()) < 0; }
