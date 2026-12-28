// R5e provider daemon.cpp extraction: ValidUtf8 and DecodeOperator.
bool ValidUtf8(const uint8_t *data,size_t length) {
  for(size_t i=0;i<length;) {
    uint8_t c=data[i];
    size_t need;
    if(c<0x80)need=0;
    else if((c&0xe0)==0xc0)need=1;
    else if((c&0xf0)==0xe0)need=2;
    else if((c&0xf8)==0xf0)need=3;
    else return false;
    if(i+need>=length)return false;
    for(size_t j=1;j<=need;++j)if((data[i+j]&0xc0)!=0x80)return false;
    i+=need+1;
  }
  return true;
}
std::string DecodeOperator(const uint8_t *data,size_t length) {
  bool has_nul=false;
  for(size_t i=0;i<length;++i)if(data[i]==0){has_nul=true;break;}
  if(!has_nul&&ValidUtf8(data,length))
    return std::string(reinterpret_cast<const char *>(data),length);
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
