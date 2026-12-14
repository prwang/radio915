#include <cblas.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
int main(){int n=1500;double*a=malloc(16l*n*n),*b=malloc(16l*n*n),*c=calloc(2l*n*n,8),al[2]={1,0};for(long i=0;i<2l*n*n;i++)a[i]=b[i]=1e-3*(i%97);struct timespec s,e;
for(int r=0;r<2;r++){clock_gettime(CLOCK_MONOTONIC,&s);cblas_zgemm(CblasColMajor,CblasNoTrans,CblasNoTrans,n,n,n,al,a,n,b,n,al,c,n);clock_gettime(CLOCK_MONOTONIC,&e);}
double t=e.tv_sec-s.tv_sec+1e-9*(e.tv_nsec-s.tv_nsec);printf("one core zgemm %.1f Gflop/s (%s)\n",8.*n*n*n/t/1e9,openblas_get_corename());}
