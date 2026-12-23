#include <cstdio>
#include <cstring>
#include <cassert>
#include "CommandParser.h"
static CommandParser p;
static bool feedLine(const char* s){ p.reset(); bool done=false; for(const char* c=s;*c;c++){ done = p.feed(*c); if(done) break;} return done; }
int main(){
  assert(feedLine("{\"cmd\":\"ping\",\"id\":42}\n")); assert(!strcmp(p.command(),"ping")); assert(p.hasId()&&p.id()==42); assert(!p.malformed());
  assert(feedLine("{\"cmd\":\"ir_send\",\"id\":7,\"code\":[0,255,69]}\r\n"));
  assert(!strcmp(p.command(),"ir_send")); assert(p.codeLength()==3 && !p.codeInvalid());
  assert(p.code()[0]==0 && p.code()[1]==255 && p.code()[2]==69);
  assert(feedLine("{ \"code\" : [ 28 , 47 , 51 ] , \"cmd\" : \"ir_send\" }\n")); assert(p.codeLength()==3 && p.code()[2]==51);
  assert(feedLine("{\"cmd\":\"ir_send\",\"code\":[1,256,3]}\n")); assert(p.codeInvalid());
  assert(feedLine("{\"cmd\":\"ir_send\",\"code\":[1,-2,3]}\n")); assert(p.codeInvalid());
  assert(feedLine("{\"cmd\":\"ir_send\",\"code\":[1,2,3,4,5,6,7,8,9]}\n")); assert(p.codeInvalid());
  assert(feedLine("{\"cmd\":\"ir_send\",\"code\":[1,2\n")); assert(p.malformed());
  p.reset(); assert(!p.feed('\n')); assert(!p.lineInProgress());
  assert(feedLine("{\"cmd\":\"x\\\"y\"}\n")); assert(!strcmp(p.command(),"x\"y"));
  assert(feedLine("{\"id\":3}\n")); assert(p.command()[0]=='\0');
  // Resincronización: línea cortada seguida de un comando completo.
  assert(feedLine("{\"cmd\":\"ir_send\",\"id\":1,\"code\":[1,2{\"cmd\":\"ping\",\"id\":9}\n"));
  assert(!strcmp(p.command(),"ping") && p.id()==9 && !p.malformed() && p.codeLength()==0);
  puts("parser OK"); return 0; }
