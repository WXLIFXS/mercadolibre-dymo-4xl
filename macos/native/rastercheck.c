#include <cups/raster.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
int main(int argc,char **argv){
 if(argc!=2)return 2; int fd=open(argv[1],O_RDONLY);if(fd<0)return 3;
 cups_raster_t *r=cupsRasterOpen(fd,CUPS_RASTER_READ);if(!r){close(fd);return 4;}
 cups_page_header2_t h;int pages=0, content=0;
 while(cupsRasterReadHeader2(r,&h)){
  pages++; unsigned char *buf=malloc(h.cupsBytesPerLine);if(!buf)return 5;
  int lo=255,hi=0;
  for(unsigned i=0;i<h.cupsHeight;i++){
    if(cupsRasterReadPixels(r,buf,h.cupsBytesPerLine)!=h.cupsBytesPerLine){free(buf);return 6;}
    for(unsigned j=0;j<h.cupsBytesPerLine;j++){if(buf[j]<lo)lo=buf[j];if(buf[j]>hi)hi=buf[j];}
  }
  free(buf);printf("page=%d width=%u height=%u bpp=%u range=%d..%d copies=%u\n",pages,h.cupsWidth,h.cupsHeight,h.cupsBitsPerPixel,lo,hi,h.NumCopies);
  if(hi>lo && h.cupsWidth>=1100 && h.cupsHeight>=1700 && h.NumCopies<=1)content++;
 }
 cupsRasterClose(r);close(fd);
 return pages==1 && content==1?0:7;
}
