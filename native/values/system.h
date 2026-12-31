/* The host implements the operating system calls. No subprocesses,
 * callbacks into other programs, networking or shell command parsing. */
#pragma once
#include "platform.h"
static W w_argc;
static W *w_argv;
static W sys_count(void){return w_argc;}
static W sys_arg(W i){
    if(i>=w_argc)w_fault("invalid argument position");
    return w_argv[i];
}
static void w_args_init(int count){
    if(count<1 || count>1048577)w_fault("invalid arguments");
    w_argc=(W)(count-1);
    w_argv=(W*)calloc((size_t)count,sizeof(W));
    if(!w_argv)w_fault("argument allocation");
}
static const char *w_path_bytes(W id,W n){
    if(!n || n>33554432)w_fault("invalid file name");
    const char *s=(const char*)w_span(id,32,n,0);
    if(memchr(s,0,(size_t)n))w_fault("invalid file name");
    return s;
}
static W w_copy_c(const char *s,size_t n){
    W x=sys_new((W)n);memcpy(w_span(x,0,(W)n,1),s,n);return x;
}
static void w_dir_push(W buf,W *len,const char *s,size_t n,size_t *count){
    if(*count>=65536 || n+1+*len>33554432)w_fault("directory too large");
    W more=*len+n+1;
    if(more>sys_len(buf))sys_resize(buf,2*more);
    Byte *p=w_span(buf,*len,n+1,1);memcpy(p,s,n);p[n]=0;
    *len=more;(*count)++;
}
#ifdef _WIN32
static wchar_t *w_path(W id,W n){
    const char *s=w_path_bytes(id,n);
    int m=MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,s,(int)n,NULL,0);
    if(m<=0 || m>32766)w_fault("invalid file name");
    wchar_t *p=(wchar_t*)calloc((size_t)m+4,sizeof(wchar_t));
    if(!p || m!=MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,s,(int)n,p,m))w_fault("invalid file name");
    return p;
}
static W w_utf8(const wchar_t *s){
    int n=WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,s,-1,NULL,0,NULL,NULL);
    if(n<=0)w_fault("invalid Windows text");
    W h=sys_new((W)n);
    int m=WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,s,-1,(char*)w_span(h,0,n,1),n,NULL,NULL);
    if(n!=m)w_fault("Windows text conversion failed");
    return sys_resize(h,(W)n-1);
}
static void w_arguments(void){
    int n=0;wchar_t **raw=CommandLineToArgvW(GetCommandLineW(),&n);
    if(!raw)w_fault("missing arguments");
    w_args_init(n);
    for(int i=1;i<n;++i)w_argv[i-1]=w_utf8(raw[i]);
    LocalFree(raw);
}
static W sys_file(W id,W n,W op){
    if(op==5)return 1;
    wchar_t *p=w_path(id,n);W r=0;
    if(op==0 || op==1){
        WIN32_FILE_ATTRIBUTE_DATA data;
        if(GetFileAttributesExW(p,GetFileExInfoStandard,&data)){
            DWORD attrs=data.dwFileAttributes;
            W kind=(attrs&FILE_ATTRIBUTE_REPARSE_POINT)?3:((attrs&FILE_ATTRIBUTE_DIRECTORY)?2:1);
            r=!op?kind:(kind==1?(((W)data.nFileSizeHigh<<32)|data.nFileSizeLow):UINT64_MAX);
        }else if(op)r=UINT64_MAX;
    }else if(op==2){
        if(!CreateDirectoryW(p,NULL))w_fault("cannot create new directory");
    }else if(op==3){
        DWORD count=GetFullPathNameW(p,0,NULL,NULL);
        if(!count || count>32768)w_fault("invalid absolute path");
        wchar_t *a=(wchar_t*)calloc((size_t)count,sizeof(wchar_t));
        if(!a)w_fault("path allocation failed");
        DWORD got=GetFullPathNameW(p,count,a,NULL);
        if(!got || got>=count)w_fault("invalid absolute path");
        r=w_utf8(a);free(a);
    }else w_fault("unknown file operation");
    free(p);return r;
}
static W sys_dir(W id,W n){
    if(sys_file(id,n,0)!=2)w_fault("expected directory");
    wchar_t *p=w_path(id,n);size_t m=wcslen(p);
    if(m && p[m-1]!=L'/' && p[m-1]!=L'\\')p[m++]=L'\\';
    p[m++]=L'*';p[m]=0;
    WIN32_FIND_DATAW data;HANDLE h=FindFirstFileW(p,&data);free(p);
    if(h==INVALID_HANDLE_VALUE){
        if(GetLastError()==ERROR_FILE_NOT_FOUND)return sys_new(0);
        w_fault("cannot list directory");
    }
    W x=sys_new(1024),len=0;size_t count=0;
    do{
        if(wcscmp(data.cFileName,L".")==0 || wcscmp(data.cFileName,L"..")==0)continue;
        W s=w_utf8(data.cFileName);
        w_dir_push(x,&len,(const char*)w_span(s,0,sys_len(s),0),(size_t)sys_len(s),&count);
        sys_free(s);
    }while(FindNextFileW(h,&data));
    DWORD last=GetLastError();FindClose(h);
    if(last!=ERROR_NO_MORE_FILES)w_fault("incomplete directory listing");
    return sys_resize(x,len);
}
static W sys_open(W id,W n){
    wchar_t *p=w_path(id,n);
    HANDLE h=CreateFileW(p,GENERIC_READ,FILE_SHARE_READ,NULL,OPEN_EXISTING,FILE_FLAG_OPEN_REPARSE_POINT,NULL);free(p);
    BY_HANDLE_FILE_INFORMATION f;
    if(h==INVALID_HANDLE_VALUE || GetFileType(h)!=FILE_TYPE_DISK || !GetFileInformationByHandle(h,&f) ||
       (f.dwFileAttributes&(FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_DIRECTORY)))w_fault("expected regular file");
    if(f.nFileSizeHigh || f.nFileSizeLow>33554432)w_fault("file too large");
    DWORD bytes=f.nFileSizeLow,got=0;Byte extra;
    W result=sys_new(bytes);
    if(!ReadFile(h,w_span(result,0,bytes,1),bytes,&got,NULL) || got!=bytes ||
       !ReadFile(h,&extra,1,&got,NULL) || got || !CloseHandle(h))w_fault("incomplete file read");
    return result;
}
static W sys_create(W id,W n,W data,W len){
    const Byte *p=w_span(data,32,len,0);
    wchar_t *name=w_path(id,n);
    HANDLE h=CreateFileW(name,GENERIC_WRITE,0,NULL,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,NULL);free(name);
    if(h==INVALID_HANDLE_VALUE)w_fault("cannot create new file");
    DWORD written=0;
    if(!WriteFile(h,p,(DWORD)len,&written,NULL) || (W)written!=len || !CloseHandle(h))w_fault("incomplete write");
    return 0;
}
static W sys_memory(W selector){
    MEMORYSTATUSEX s;s.dwLength=sizeof(s);
    if(!GlobalMemoryStatusEx(&s))return (W)INT64_MIN;
    return selector?(W)s.ullAvailPageFile:(W)s.ullAvailPhys;
}
#else
static char *w_path(W id,W n){
    const char *s=w_path_bytes(id,n);char *p=(char*)malloc((size_t)n+1);
    if(!p)w_fault("path allocation");
    memcpy(p,s,(size_t)n);p[n]=0;return p;
}
static void w_arguments(int count,const char *const *argv){
    w_args_init(count);
    for(int i=1;i<count;++i){
        if(!argv[i])w_fault("missing argument");
        w_argv[i-1]=w_copy_c(argv[i],strlen(argv[i]));
    }
}
static W sys_file(W id,W n,W op){
    if(op==5)return 0;
    char *p=w_path(id,n);W r=0;
    if(op==0 || op==1){
        struct stat st;
        if(lstat(p,&st)==0){
            W kind=S_ISLNK(st.st_mode)?3:(S_ISDIR(st.st_mode)?2:(S_ISREG(st.st_mode)?1:4));
            r=!op?kind:(kind==1?(W)st.st_size:UINT64_MAX);
        }else if(op)r=UINT64_MAX;
    }else if(op==2){
        if(mkdir(p,0777))w_fault("cannot create new directory");
    }else if(op==3){
        char *base=getcwd(NULL,0);if(!base)w_fault("cannot read working directory");
        r=w_copy_c(base,strlen(base));free(base);
    }else w_fault("unknown file operation");
    free(p);return r;
}
static W sys_dir(W id,W n){
    char *p=w_path(id,n);int fd=open(p,O_RDONLY|O_CLOEXEC|O_DIRECTORY|O_NOFOLLOW);free(p);
    if(fd<0)w_fault("expected directory");
    DIR *dir=fdopendir(fd);if(!dir)w_fault("cannot list directory");
    W x=sys_new(1024),len=0;size_t count=0;
    for(;;){
        errno=0;struct dirent *e=readdir(dir);
        if(!e){if(errno)w_fault("incomplete directory listing");break;}
        if(!strcmp(e->d_name,".")||!strcmp(e->d_name,".."))continue;
        w_dir_push(x,&len,e->d_name,strlen(e->d_name),&count);
    }
    if(closedir(dir))w_fault("directory close failed");
    return sys_resize(x,len);
}
static W sys_open(W id,W n){
    char *p=w_path(id,n);int fd=open(p,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);free(p);
    struct stat st;
    if(fd<0 || fstat(fd,&st)!=0 || !S_ISREG(st.st_mode))w_fault("expected regular file");
    if(st.st_size<0 || st.st_size>33554432)w_fault("file too large");
    W len=(W)st.st_size,buf=sys_new(len),pos=0;Byte extra;
    while(pos<len){
        ssize_t amount=read(fd,w_span(buf,pos,len-pos,1),(size_t)(len-pos));
        if(amount<0 && errno==EINTR)continue;
        if(amount<1)w_fault("incomplete file read");
        pos+=(W)amount;
    }
    if(read(fd,&extra,1)!=0 || close(fd))w_fault("incomplete file read");
    return buf;
}
static W sys_create(W id,W n,W data,W len){
    const Byte *bytes=w_span(data,32,len,0);char *p=w_path(id,n);
    int fd=open(p,O_CREAT|O_EXCL|O_WRONLY|O_CLOEXEC,0644);free(p);
    if(fd<0)w_fault("cannot create new file");
    W pos=0;
    while(pos<len){
        ssize_t amount=write(fd,bytes+pos,(size_t)(len-pos));
        if(amount<0 && errno==EINTR)continue;
        if(amount<1)w_fault("incomplete write");
        pos+=(W)amount;
    }
    if(close(fd))w_fault("write close failed");
    return 0;
}
static W sys_memory(W selector){
    FILE *input=fopen("/proc/meminfo","r");
    if(!input)return (W)INT64_MIN;
    char line[256],key[64];long long available=-1,free_kb=-1,limit=-1,used=-1,value=0;
    while(fgets(line,sizeof(line),input)){
        if(sscanf(line,"%63s %lld",key,&value)!=2 || value<0 || value>INT64_MAX/1024)continue;
        if(!strcmp(key,"MemAvailable:"))available=value;
        else if(!strcmp(key,"MemFree:"))free_kb=value;
        else if(!strcmp(key,"CommitLimit:"))limit=value;
        else if(!strcmp(key,"Committed_AS:"))used=value;
    }
    fclose(input);
    if(selector)return limit>=0 && used>=0?(W)((limit-used)*1024):(W)INT64_MIN;
    if(available<0)available=free_kb;
    return available<0?(W)INT64_MIN:(W)(available*1024);
}
#endif
