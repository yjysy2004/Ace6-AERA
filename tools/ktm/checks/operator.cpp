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
  using namespace aera::mobile;
  assert(ResolveOperatorName(460,0,nullptr,0)=="中国移动");
  assert(ResolveOperatorName(460,1,nullptr,0)=="中国联通");
  assert(ResolveOperatorName(460,11,nullptr,0)=="中国电信");
  assert(ResolveOperatorName(460,15,nullptr,0)=="中国广电");
  assert(ResolveOperatorName(460,99,nullptr,0).empty());
  assert(ResolveOperatorName(310,260,nullptr,0).empty());
  assert(ResolveOperatorName(460,11,reinterpret_cast<const uint8_t*>("China Telecom"),13)=="China Telecom");
  for(size_t n : {1,2,15,32}) {
    std::string pad(n,0);
    for(auto name:{"China","A","中国联通","中国电信","5G"})assert(decode(name+pad)==name);
    assert(decode(pad).empty());
  }
  assert(!aera::mobile::ValidUtf8((const uint8_t*)"\xc0\x80",2));
  assert(!aera::mobile::ValidUtf8((const uint8_t*)"\xed\xa0\x80",3));
}
