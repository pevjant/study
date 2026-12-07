from dispatch import schedule
j=[('c',1,['a']),('a',3,[]),('b',1,[])]
assert schedule(j,2)=={'a':(0,3),'b':(0,1),'c':(3,4)}
print('public example passed')
