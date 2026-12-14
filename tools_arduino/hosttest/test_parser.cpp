#include <cstdio>
#include <cstring>
#include <cassert>
#include "CommandParser.h"
static uint8_t buf[10];
static CommandParser p(buf, 10);
static bool feedLine(const char* s){ p.reset(); bool done=false; for(const char* c=s;*c;c++){ done = p.feed(*c); if(done) break;} return done; }
int main(){
  assert(feedLine("{\"cmd\":\"ping\",\"id\":42}\n")); assert(!strcmp(p.command(),"ping")); assert(p.hasId()&&p.id()==42); assert(!p.malformed());
  assert(feedLine("{\"cmd\":\"ir_send\",\"id\":7,\"freq\":36,\"data\":[9000,4500,560,1690,560]}\r\n"));
  assert(!strcmp(p.command(),"ir_send")); assert(p.frequencyKhz()==36); assert(p.pulseCount()==5);
  assert(buf[0]==180 && buf[1]==90 && buf[2]==11 && buf[3]==34 && buf[4]==11);
  assert(feedLine("{ \"data\" : [ 100 , 20000 ] , \"cmd\" : \"ir_send\" }\n")); assert(p.pulseCount()==2 && buf[0]==2 && buf[1]==255);
  assert(feedLine("{\"cmd\":\"ir_send\",\"data\":[1,2,3,4,5,6,7,8,9,10,11,12]}\n")); assert(p.overflowed() && p.pulseCount()==12);
  assert(feedLine("{\"cmd\":\"ir_send\",\"data\":[1,2\n")); assert(p.malformed());
  p.reset(); assert(!p.feed('\n')); assert(!p.lineInProgress());
  assert(feedLine("{\"cmd\":\"x\\\"y\"}\n")); assert(!strcmp(p.command(),"x\"y"));
  assert(feedLine("{\"id\":3}\n")); assert(p.command()[0]=='\0');
  // Resincronización: línea cortada seguida de un comando completo.
  assert(feedLine("{\"cmd\":\"ir_send\",\"id\":1,\"data\":[1,2{\"cmd\":\"ping\",\"id\":9}\n"));
  assert(!strcmp(p.command(),"ping") && p.id()==9 && !p.malformed() && p.pulseCount()==0);
  puts("parser OK"); return 0; }
