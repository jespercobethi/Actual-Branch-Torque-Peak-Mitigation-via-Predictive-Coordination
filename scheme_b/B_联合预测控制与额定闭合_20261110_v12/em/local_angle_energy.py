import numpy as np
def basis(currents,powers,dx=0,dy=0):
 x=np.atleast_2d(currents)[:,0]/80.;y=np.atleast_2d(currents)[:,1]/80.;columns=[]
 for a,b in powers:
  if a<dx or b<dy:columns.append(np.zeros(len(x)));continue
  f=1
  for k in range(dx):f*=a-k
  for k in range(dy):f*=b-k
  columns.append(f*x**(a-dx)*y**(b-dy))
 return np.array(columns).T
def evaluate(currents,angles_rad,model):
 currents=np.atleast_2d(currents);angle=np.broadcast_to(np.asarray(angles_rad),len(currents));c=np.asarray(model['base_coefficients']);p=model['base_powers'];h=np.asarray(model['angular_coefficients']);q=model['angular_powers']
 ld=basis(currents,p,1,0)@c+angle*(basis(currents,q,1,0)@h)/80.;lq=basis(currents,p,0,1)@c+angle*(basis(currents,q,0,1)@h)/80.
 Ldd=(basis(currents,p,2,0)@c)/80.+angle*(basis(currents,q,2,0)@h)/6400.;Lqq=(basis(currents,p,0,2)@c)/80.+angle*(basis(currents,q,0,2)@h)/6400.;Lcross=(basis(currents,p,1,1)@c)/80.+angle*(basis(currents,q,1,1)@h)/6400.
 torque=1.5*(3*(ld*currents[:,1]-lq*currents[:,0])+basis(currents,q)@h)
 return np.column_stack([ld,lq]),np.array([[Ldd,Lcross],[Lcross,Lqq]]).transpose(2,0,1),torque
