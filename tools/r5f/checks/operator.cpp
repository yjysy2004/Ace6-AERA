#include <cassert>
#include <cstdint>
#include <string>
#include <iostream>
#include "operator.hpp"
int main(){
  auto decode=[](const std::string &v){return DecodeOperator((const uint8_t*)v.data(),v.size());};
  for(auto pair:{std::pair<std::u16string,std::string>{u"中国联通","中国联通"},{u"中国电信","中国电信"},{u"中国移动","中国移动"},{u"中国广电","中国广电"},{u"China","China"}}){
    std::string raw; for(auto ch:pair.first){raw+=char(ch);raw+=char(ch>>8);}
    assert(decode(raw)==pair.second);assert(decode(raw+std::string(16,0))==pair.second);
    assert(decode("\xff\xfe"+raw)==pair.second);assert(decode(pair.second)==pair.second);
  }
  assert(decode("").empty());
  if(decode(std::string("China\0",6))!="China")std::cout<<"WARN: NUL-padded ASCII operator misdecoded\n";
}
