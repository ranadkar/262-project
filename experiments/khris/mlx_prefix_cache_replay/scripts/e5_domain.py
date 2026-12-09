"""Fixed replay workload and a tokenizer-independent mask decoder."""
def available_tools(n,state):
 return [f'tool_{i:03}' for i in range(n) if i==0 or i%2==state%2]
def schema(names):
 return {'oneOf':[{'type':'object','properties':{'tool':{'const':name},'args':{'type':'object','properties':{},'additionalProperties':False}},'required':['tool','args'],'additionalProperties':False} for name in names]}
def common_prefix(a,b):
 for i,(x,y) in enumerate(zip(a,b)):
  if x!=y:return i
 return min(len(a),len(b))
def decode_bitmask(words,vocab_size):
 out=[]
 for i,word in enumerate(words):
  bits=int(word)&0xffffffff
  while bits:
   least=bits&-bits;j=least.bit_length()-1;idx=i*32+j
   if idx<vocab_size:out.append(idx)
   bits-=least
 return out

def tool_definitions(names):
 return [{'type':'function','function':{'name':name,'description':f'Look up ledger item with {name}. Return a status record. This tool has no side effect.','parameters':{'type':'object','properties':{},'additionalProperties':False}}} for name in names]
