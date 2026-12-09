function Get-G0RuntimeIdentity {
 [CmdletBinding()]
 param([Parameter(Mandatory=$true)][string]$MatlabExe,[Parameter(Mandatory=$true)][string]$PythonExe)
 $matlabPath=[IO.Path]::GetFullPath($MatlabExe)
 $pythonPath=[IO.Path]::GetFullPath($PythonExe)
 foreach($path in @($matlabPath,$pythonPath)){if(-not(Test-Path -LiteralPath $path -PathType Leaf)){throw "Runtime executable missing: $path"}}
 $root=Split-Path $matlabPath -Parent
 for($depth=0;$depth -lt 4 -and -not(Test-Path -LiteralPath (Join-Path $root 'VersionInfo.xml'));$depth++){$root=Split-Path $root -Parent}
 if(-not $root -or -not(Test-Path -LiteralPath (Join-Path $root 'VersionInfo.xml'))){throw 'MATLAB root cannot be identified from executable; VersionInfo.xml is required'}
 [xml]$version=Get-Content -LiteralPath (Join-Path $root 'VersionInfo.xml') -Raw
 $relativeFiles=@('VersionInfo.xml','bin/win64/MATLAB.exe','bin/win64/libxml2.dll','bin/win64/libmwxmlutils.dll','bin/win64/libmwflhttpclient_core.dll','bin/win64/addons_registry_core.dll','toolbox/optim/optim/linprog.m','toolbox/optim/optim/quadprog.m')
 $files=@()
 foreach($relative in $relativeFiles){
  $path=Join-Path $root $relative
  if(-not(Test-Path -LiteralPath $path -PathType Leaf)){throw "Required MATLAB runtime or solver file missing: $path"}
  $files += [ordered]@{path=$relative;sha256=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant();bytes=(Get-Item -LiteralPath $path).Length}
 }
 return [ordered]@{schema='g0_runtime_identity_v1';matlab_executable=$matlabPath;matlab_executable_sha256=(Get-FileHash -LiteralPath $matlabPath -Algorithm SHA256).Hash.ToLowerInvariant();matlab_root=$root;version=[string]$version.MathWorks_version_info.version;release=[string]$version.MathWorks_version_info.release;description=[string]$version.MathWorks_version_info.description;matlab_files=$files;python_executable=$pythonPath;python_executable_sha256=(Get-FileHash -LiteralPath $pythonPath -Algorithm SHA256).Hash.ToLowerInvariant()}
}
