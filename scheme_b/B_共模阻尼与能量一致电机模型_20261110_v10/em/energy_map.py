import numpy as np
def powers(degree):return [(a,total-a) for total in range(1,degree+1) for a in range(total,-1,-1)]
def derivative_matrix(current,terms,dx=0,dy=0):
 current=np.atleast_2d(current)/80.;x,y=current[:,0],current[:,1];columns=[]
 for a,b in terms:
  if a<dx or b<dy:columns.append(np.zeros(len(x)));continue
  factor=1
  for k in range(dx):factor*=a-k
  for k in range(dy):factor*=b-k
  columns.append(factor*x**(a-dx)*y**(b-dy))
 return np.array(columns).T
def flux(current,c,terms):return np.column_stack([derivative_matrix(current,terms,1,0)@c,derivative_matrix(current,terms,0,1)@c])
def hessian(current,c,terms):
 d=derivative_matrix(current,terms,2,0)@c/80.;q=derivative_matrix(current,terms,0,2)@c/80.;cross=derivative_matrix(current,terms,1,1)@c/80.
 return np.array([[d,cross],[cross,q]]).transpose(2,0,1)
def normalized_coenergy(current,c,terms):return 80.*(derivative_matrix(current,terms)@c)
def bernstein_matrices(c,terms):
 # Degree<=4 gives Hessian degree<=2. Tensor Bernstein coefficients over box.
 sample=np.array([[id_,iq] for id_ in [-40,0,40] for iq in [0,41,82]])
 H=hessian(sample,c,terms).reshape(3,3,2,2);M=np.array([[1,0,0],[.25,.5,.25],[0,0,1.] ]);inverse=np.linalg.inv(M)
 return np.einsum('ai,ijxy,bj->abxy',inverse,H,inverse).reshape(9,2,2)
