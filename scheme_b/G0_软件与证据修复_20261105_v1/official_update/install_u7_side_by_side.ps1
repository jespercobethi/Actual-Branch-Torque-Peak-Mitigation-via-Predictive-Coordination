$ErrorActionPreference='Stop'
$base=$PSScriptRoot
$mpm=Join-Path $base 'mpm.exe'
$destination='E:/MATLAB_R2021b_U7_G0'
$statusFile=Join-Path $base 'mpm_install_status.json'
$outputLog=Join-Path $base 'mpm_install_u7.log'
function Save-Status($value){$tmp=$statusFile+'.partial';$value|ConvertTo-Json -Depth 8|Set-Content -LiteralPath $tmp -Encoding UTF8;Move-Item -LiteralPath $tmp -Destination $statusFile -Force}
$record=[ordered]@{started_utc=[DateTime]::UtcNow.ToString('o');status='STARTING';release_requested='R2021bU7';destination=$destination;products=@('MATLAB','Optimization_Toolbox');original_installation='E:/matlab';original_installation_targeted=$false;log=$outputLog}
try {
 $isAdmin=([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
 if(-not $isAdmin){throw 'Official MPM requires an elevated process on Windows'}
 $record.elevated=$true
 $signature=Get-AuthenticodeSignature -LiteralPath $mpm
 if($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'MathWorks'){throw 'MPM signature check failed'}
 $receipt=Get-Content -LiteralPath (Join-Path $base 'mpm_download_receipt.json') -Raw|ConvertFrom-Json
 if((Get-FileHash -LiteralPath $mpm -Algorithm SHA256).Hash -ne $receipt.sha256){throw 'MPM file differs from verified download'}
 if(Test-Path -LiteralPath $destination){throw 'Destination already exists; preserve it and inspect before retrying'}
 if(Test-Path -LiteralPath $outputLog){throw 'Installation log already exists; preserve the prior attempt'}
 $record.status='INSTALLING';Save-Status $record
 $ErrorActionPreference='Continue'
 & $mpm install --release=R2021bU7 --destination=E:/MATLAB_R2021b_U7_G0 --products=MATLAB Optimization_Toolbox 2>&1 | Out-File -LiteralPath $outputLog -Encoding UTF8
 $nativeExit=$LASTEXITCODE
 $ErrorActionPreference='Stop'
 $record.exit_code=$nativeExit
 if($nativeExit -ne 0){throw "Official MPM returned exit code $nativeExit"}
 [xml]$version=Get-Content -LiteralPath (Join-Path $destination 'VersionInfo.xml') -Raw
 $record.installed_version=[string]$version.MathWorks_version_info.version
 $record.installed_release=[string]$version.MathWorks_version_info.release
 $record.installed_description=[string]$version.MathWorks_version_info.description
 if($record.installed_release -ne 'R2021b' -or $record.installed_description -notmatch 'Update 7'){throw 'Installed VersionInfo does not confirm the requested R2021b Update 7'}
 $record.status='INSTALLED_RUNTIME_VALIDATION_PENDING'
 $record.finished_utc=[DateTime]::UtcNow.ToString('o');Save-Status $record
 exit 0
} catch {
 $record.status='FAILED';$record.error=$_.Exception.Message
 $record.finished_utc=[DateTime]::UtcNow.ToString('o');Save-Status $record
 exit 1
}
