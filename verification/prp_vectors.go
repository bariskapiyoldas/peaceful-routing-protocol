// Verify the draft examples using only Go's standard library and public test data.
// This is a wire-format check, not a second routing implementation.
package main

import (
 "bytes"
 "crypto/ed25519"
 "crypto/hmac"
 "crypto/sha256"
 "encoding/binary"
 "encoding/hex"
 "encoding/xml"
 "fmt"
 "os"
 "strings"
)

type section struct {
 Anchor string `xml:"anchor,attr"`
 Values []string `xml:"sourcecode"`
}

func examples(path string) ([][]byte,error) {
 var doc struct {Sections []section `xml:"middle>section"`}
 raw,err:=os.ReadFile(path)
 if err!=nil{return nil,err}
 if err=xml.Unmarshal(raw,&doc);err!=nil{return nil,err}
 for _,s:=range doc.Sections{
  if s.Anchor!="vectors"{continue}
  if len(s.Values)!=3{return nil,fmt.Errorf("expected three examples")}
  var values [][]byte
  for _,v:=range s.Values{
   b,err:=hex.DecodeString(strings.Join(strings.Fields(v),""))
   if err!=nil{return nil,err}
   values=append(values,b)
  }
  return values,nil
 }
 return nil,fmt.Errorf("missing vectors section")
}

func encode(fields ...any) []byte {
 var b bytes.Buffer
 for _,field:=range fields{
  if err:=binary.Write(&b,binary.BigEndian,field);err!=nil{panic(err)}
 }
 return b.Bytes()
}

func check(path string) error {
 v,err:=examples(path)
 if err!=nil{return err}
 router:= [4]byte{21,3,19,89}
 domain:= uint32(65000)
 seq:=uint64(1<<32+1)
 hello:=encode(uint32(1),uint64(1000000),uint64(0),uint32(0),uint64(0x1111111111111111),uint64(0),uint32(0),uint16(1),uint32(2))
 packet:=encode([]byte("PRPc"),uint8(2),uint8(1),uint16(len(hello)),router,domain,seq,hello)
 key:=make([]byte,32)
 for i:=range key{key[i]=byte(i)}
 mac:=hmac.New(sha256.New,key)
 mac.Write(packet)
 if !bytes.Equal(v[0],append(packet,mac.Sum(nil)[:16]...)){return fmt.Errorf("HELLO or authentication tag differs")}
 priv:=ed25519.NewKeyFromSeed(bytes.Repeat([]byte{1},32))
 pub:=priv.Public().(ed25519.PublicKey)
 if !bytes.Equal(pub,v[1]){return fmt.Errorf("public key differs")}
 link:=encode(uint32(2),uint32(1000),uint32(0),uint32(1000000),uint8(0))
 prefix:=encode([4]byte{10,0,1,0},uint8(24),uint32(0),uint8(0),uint8(0))
 body:=func(lifetime uint16) []byte{return encode(router,seq,lifetime,uint16(1),uint16(1),link,prefix)}
 message:=encode([]byte("PRP-LSP-2\x00"),domain,body(0))
 expected:=append(body(60),ed25519.Sign(priv,message)...)
 if !bytes.Equal(expected,v[2]){return fmt.Errorf("signed LSP differs")}
 if !ed25519.Verify(pub,message,v[2][len(body(60)):]){return fmt.Errorf("signature verification failed")}
 return nil
}

func main(){
 if len(os.Args)<2{fmt.Fprintln(os.Stderr,"usage: go run verification/prp_vectors.go DRAFT.xml ...");os.Exit(2)}
 for _,path:=range os.Args[1:]{
  if err:=check(path);err!=nil{fmt.Fprintln(os.Stderr,path,err);os.Exit(1)}
  fmt.Println(path,"HELLO, tag, public key and signed LSP match")
 }
}
