#pragma once
#include <cstdint>
#include <cstddef>
#include <string>
namespace aera::mobile {
inline bool ValidUtf8(const uint8_t *data,size_t length) {
  for(size_t i=0;i<length;) {
    uint8_t c=data[i];
    size_t need;
    if(c<0x80)need=0;
    else if(c>=0xc2 && c<=0xdf)need=1;
    else if((c&0xf0)==0xe0)need=2;
    else if(c>=0xf0 && c<=0xf4)need=3;
    else return false;
    if(i+need>=length)return false;
    for(size_t j=1;j<=need;++j)if((data[i+j]&0xc0)!=0x80)return false;
    if((c==0xe0 && data[i+1]<0xa0) || (c==0xed && data[i+1]>=0xa0) ||
       (c==0xf0 && data[i+1]<0x90) || (c==0xf4 && data[i+1]>=0x90)) return false;
    i+=need+1;
  }
  return true;
}
inline std::string DecodeOperator(const uint8_t *data,size_t length) {
  // QMI may append one or more zero bytes to either representation.
  // Probe only the unpadded prefix, but preserve every original UTF-16 unit.
  size_t used=length;
  while(used && !data[used-1]) --used;
  if(!used) return {};
  bool embedded_zero=false;
  for(size_t i=0;i<used;++i) if(!data[i]) {embedded_zero=true; break;}
  if(!embedded_zero && ValidUtf8(data,used))
    return std::string(reinterpret_cast<const char *>(data),used);
  std::string out;
  for(size_t i=0;i+1<length;) {
    uint32_t cp=static_cast<uint32_t>(data[i])|(static_cast<uint32_t>(data[i+1])<<8);
    i+=2;
    if(cp==0)break;
    if(cp==0xfeff)continue;
    if(cp>=0xd800&&cp<=0xdbff) {
      if(i+1>=length)continue;
      uint32_t low=static_cast<uint32_t>(data[i])|(static_cast<uint32_t>(data[i+1])<<8);
      if(low<0xdc00||low>0xdfff)continue;
      i+=2;
      cp=0x10000+((cp-0xd800)<<10)+(low-0xdc00);
    } else if(cp>=0xdc00&&cp<=0xdfff)continue;
    if(cp<0x80)out+=static_cast<char>(cp);
    else if(cp<0x800) {
      out+=static_cast<char>(0xc0|(cp>>6));
      out+=static_cast<char>(0x80|(cp&0x3f));
    } else if(cp<0x10000) {
      out+=static_cast<char>(0xe0|(cp>>12));
      out+=static_cast<char>(0x80|((cp>>6)&0x3f));
      out+=static_cast<char>(0x80|(cp&0x3f));
    } else {
      out+=static_cast<char>(0xf0|(cp>>18));
      out+=static_cast<char>(0x80|((cp>>12)&0x3f));
      out+=static_cast<char>(0x80|((cp>>6)&0x3f));
      out+=static_cast<char>(0x80|(cp&0x3f));
    }
  }
  while(!out.empty()&&(out.back()==' '||out.back()=='\0'))out.pop_back();
  return out;
}
// QMI NAS 0x24 TLV 0x12 normally carries MCC/MNC followed by an optional
// description. Some subscriptions return an empty description; use the
// current PLMN to keep the UI's operator line meaningful.
inline const char *OperatorNameFromPlmn(uint16_t mcc,uint16_t mnc) {
  if(mcc!=460)return nullptr;
  switch(mnc) {
    case 0: case 2: case 4: case 7: case 8: return "中国移动";
    case 1: case 6: case 9: return "中国联通";
    case 3: case 5: case 11: return "中国电信";
    case 15: case 17: return "中国广电";
    default: return nullptr;
  }
}
inline std::string ResolveOperatorName(uint16_t mcc,uint16_t mnc,
                                       const uint8_t *description,size_t length) {
  std::string name=description&&length?DecodeOperator(description,length):std::string();
  if(name.empty()) {
    const char *fallback=OperatorNameFromPlmn(mcc,mnc);
    if(fallback)name=fallback;
  }
  return name;
}
} // namespace aera::mobile
