function hex=sha256_file(path)
% Stream through the installed Windows .NET crypto API; no JVM or large JNI copy.
stream=System.IO.File.OpenRead(path);closeStream=onCleanup(@()stream.Close());
engine=System.Security.Cryptography.SHA256.Create();closeEngine=onCleanup(@()engine.Dispose());
v=uint8(engine.ComputeHash(stream));hex=lower(reshape(dec2hex(v,2)',1,[]));
end
