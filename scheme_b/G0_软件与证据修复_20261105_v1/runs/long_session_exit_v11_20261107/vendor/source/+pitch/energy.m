function E=energy(x,p)
z=reshape(x(1:4*p.n),4,p.n); delta=z(1,:)./p.N-x(end-1);
E=.5*sum(p.J.*z(2,:).^2)+.5*p.Jbeta*x(end)^2+...
    .5*sum(p.k.*delta.^2)+.75*sum(p.Ld.*z(3,:).^2+p.Lq.*z(4,:).^2);
end
