// Trusted test launcher. The parent starts this before any sandbox probe code.
// No caller-supplied executable, environment or resource limit.
#include <sys/resource.h>
#include <unistd.h>
#include <string.h>
#include <mach-o/dyld.h>
#include <limits.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    if (argc != 2 || (strcmp(argv[1],"child") && strncmp(argv[1],"fault-",6))) return 90;
    char self[PATH_MAX], executable[PATH_MAX];
    uint32_t n = sizeof(self);
    if (_NSGetExecutablePath(self,&n) || !realpath(self,executable)) return 91;
    char *leaf = strrchr(executable,'/');
    if (!leaf) return 91;
    leaf[1] = 0;
    if (strlcat(executable,"../MacOS/Probe",sizeof(executable)) >= sizeof(executable)) return 91;
    const struct rlimit zero = {0,0};
    struct rlimit check;
    if (setrlimit(RLIMIT_NPROC,&zero) || setrlimit(RLIMIT_CORE,&zero) ||
        getrlimit(RLIMIT_NPROC,&check) || check.rlim_cur || check.rlim_max) return 92;
    char *const args[] = {executable,argv[1],NULL};
    char *const empty[] = {NULL};
    execve(executable,args,empty);
    return 93;
}
