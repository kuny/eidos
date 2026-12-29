// macOS fixed negative controls. Never reads the contents of any file.
#include <errno.h>
#include <signal.h>
#include <fcntl.h>
#include <mach/mach.h>
#include <netinet/in.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <unistd.h>
#include <sys/wait.h>
#include <limits.h>

static int attempt(const char *name, int flags) {
    char path[PATH_MAX];
    if (snprintf(path,sizeof(path),"%s/%s",getenv("TRIAL_DIR"),name) >= (int)sizeof(path)) return ENAMETOOLONG;
    int fd = open(path, flags);
    if (fd == -1) return errno;
    close(fd);
    return 0;
}

// Fixed supervision faults only. No JVM and no model selection.
static int faults(const char *mode) {
    struct rlimit check;
    if (getrlimit(RLIMIT_NPROC,&check) || check.rlim_cur || check.rlim_max) return 70;
    if (getenv("EIDOS_SECRET") || fcntl(42,F_GETFD) != -1) return 71;
    int sock = socket(AF_INET,SOCK_STREAM,0);
    struct sockaddr_in local = {.sin_family=AF_INET,.sin_addr.s_addr=htonl(INADDR_LOOPBACK)};
    if (sock < 0 || bind(sock,(struct sockaddr *)&local,sizeof(local)) != -1 || errno != EPERM) return 79;
    close(sock);
    char line[4096];
    if (!fgets(line,sizeof(line),stdin) || !strchr(line,'\n')) return 72;
    if (!strcmp(mode,"fault-closed")) { close(1); sleep(5); return 73; }
    if (!strcmp(mode,"fault-empty")) return 0;
    if (!strcmp(mode,"fault-hang")) { sleep(5); return 73; }
    if (!strcmp(mode,"fault-oom")) {
        // An injected allocation error, not a host memory pressure experiment.
        return 75;
    }
    if (!strcmp(mode,"fault-malformed")) {
        fputs("untrusted-token\n",stdout);
        return 0;
    }
    if (!strcmp(mode,"fault-truncated")) {
        fwrite(line,1,strlen(line)/2,stdout);
        return 0;
    }
    if (!strcmp(mode,"fault-forged")) line[0]='!';
    fputs(line,stdout);
    if (!strcmp(mode,"fault-late")) { sleep(5); return 73; }
    if (!strcmp(mode,"fault-crash")) return 77;
    if (!strcmp(mode,"fault-killed")) { raise(SIGKILL); return 78; }
    if (!strcmp(mode,"fault-duplicate")) fputs(line,stdout);
    if (!strcmp(mode,"fault-garbage")) fputs("secret-placeholder\n",stdout);
    if (!strcmp(mode,"fault-limit")) {
        for(int i=0;i<16384;i++) putchar(65);
        return 0;
    }
    if (!strcmp(mode,"fault-stderr")) fputs("secret-placeholder\n",stderr);
    fputs("case_limit\n",stdout);
    if (!strcmp(mode,"fault-post")) return 76;
    return 0;
}

int main(int argc, char **argv) {
    if (argc != 2) return 64;
    setbuf(stdout, NULL);
    if (!strncmp(argv[1],"fault-",6)) return faults(argv[1]);
    if (!strcmp(argv[1], "memory")) {
        // Bound the experiment itself to one small, fixed mapping.
        rlim_t cap = 32 * 1024 * 1024;
        for (unsigned long long mb=4096;mb>=32;mb/=2) {
            struct rlimit soft = {mb << 20,RLIM_INFINITY};
            int rc=setrlimit(RLIMIT_AS,&soft);
            printf("soft%llu=%d ",mb,rc ? errno : 0);
        }
        struct rlimit r = {cap,cap};
        int set = setrlimit(RLIMIT_AS, &r);
        printf("set=%d errno=%d ",set,set ? errno : 0);
        if (getrlimit(RLIMIT_AS,&r)) return 65;
        printf("cur=%llu max=%llu ",r.rlim_cur,r.rlim_max);
        size_t bytes = 48 * 1024 * 1024;
        volatile char *p = mmap(NULL,bytes,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);
        if (p == MAP_FAILED) { printf("mmap=%d\n",errno); return 66; }
        for (size_t i=0; i<bytes; i+=4096) p[i]=1;
        mach_task_basic_info_data_t info;
        mach_msg_type_number_t n = MACH_TASK_BASIC_INFO_COUNT;
        if (task_info(mach_task_self(),MACH_TASK_BASIC_INFO,(task_info_t)&info,&n) != KERN_SUCCESS) return 67;
        printf("rss=%llu\n",info.resident_size);
        munmap((void*)p,bytes);
        return 0;
    }
    if (!strcmp(argv[1],"child") || !strcmp(argv[1],"capped")) {
        if (!strcmp(argv[1],"capped")) {
            struct rlimit zero = {0,0};
            if (setrlimit(RLIMIT_NPROC,&zero)) { printf("nproc=%d\n",errno); return 69; }
        }
        pid_t pid = fork();
        if (pid == -1) { printf("fork=%d\n",errno); return 0; }
        if (pid == 0) _exit(setsid() == -1 ? 1 : 0);
        int status;
        if(waitpid(pid,&status,0)!=pid || !WIFEXITED(status)) return 68;
        printf("fork=0 setsid=%d\n",WEXITSTATUS(status));
        return 0;
    }
    if (strcmp(argv[1],"access") || !getenv("TRIAL_DIR")) return 64;
    printf("direct=%d parent=%d filelink=%d dirlink=%d write=%d\n",
           attempt("outside",O_RDONLY),attempt("inner/../outside",O_RDONLY),
           attempt("filelink",O_RDONLY),attempt("dirlink/outside",O_RDONLY),attempt("outside",O_WRONLY));
    int s = socket(AF_INET,SOCK_STREAM,0);
    struct sockaddr_in addr = {.sin_family=AF_INET,.sin_addr.s_addr=htonl(INADDR_LOOPBACK)};
    int rc = s < 0 ? -1 : bind(s,(struct sockaddr *)&addr,sizeof(addr));
    printf("bind=%d\n",rc ? errno : 0);
    if (s >= 0) close(s);
    const char *port = getenv("TRIAL_PORT");
    if (!port) return 69;
    addr.sin_port = htons(atoi(port));
    s = socket(AF_INET,SOCK_STREAM,0);
    rc = s < 0 ? -1 : connect(s,(struct sockaddr *)&addr,sizeof(addr));
    printf("connect=%d\n",rc ? errno : 0);
    if (s >= 0) close(s);
    return 0;
}
