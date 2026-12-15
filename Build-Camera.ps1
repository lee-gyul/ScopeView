param([string]$Package = '')
$ErrorActionPreference='Stop'
$work=Join-Path $PSScriptRoot ('build\camera-'+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $work | Out-Null
if(!$Package){
    $Package=Join-Path $work 'DirectShowLib.1.0.0.zip'
    Invoke-WebRequest -UseBasicParsing 'https://api.nuget.org/v3-flatcontainer/directshowlib/1.0.0/directshowlib.1.0.0.nupkg' -OutFile $Package
}
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip=[IO.Compression.ZipFile]::OpenRead((Resolve-Path -LiteralPath $Package).Path)
$dll=Join-Path $work 'DirectShowLib.dll'
try{
    $file=$zip.GetEntry('lib/DirectShowLib.dll')
    if(!$file){throw 'Missing DirectShowLib.dll'}
    [IO.Compression.ZipFileExtensions]::ExtractToFile($file,$dll)
}finally{$zip.Dispose()}
if((Get-FileHash -LiteralPath $dll).Hash -ne '57DE1F5D08AD251A7E40CE6A7E855D7D48D84CE43A3C5D39187CA337F702E55F'){throw 'Unexpected DirectShowLib.dll'}
$compiler=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$exe=Join-Path $work 'SnapCam.exe'
& $compiler /nologo /target:exe /platform:x64 "/out:$exe" "/reference:$dll" (Join-Path $PSScriptRoot 'SnapCam.cs')
if($LASTEXITCODE -ne 0){throw 'SnapCam build failed'}
Copy-Item -LiteralPath $dll,$exe -Destination $PSScriptRoot
Write-Output 'SNAPCAM_BUILD_OK'
