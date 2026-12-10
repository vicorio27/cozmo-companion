# Firmar el ejecutable (code signing)

El exe incluido en el repo está **autofirmado** (`cozmo-companion-selfsigned.cer`,
solo integridad: prueba que el binario no cambió desde la firma, pero Windows
seguirá mostrando el aviso de editor desconocido). Para que SmartScreen no
avise hacen falta una de estas rutas:

## Ruta A (recomendada): Azure Trusted Signing — ~10 USD/mes

La opción más barata para proyectos pequeños/open source:

1. Crea una cuenta de Azure y un recurso **Trusted Signing** (región disponible, p. ej. *East US*).
2. Completa la validación de identidad de la organización/persona (puede tardar).
3. Crea un **certificate profile** y anota: *Selected Identity*, *Certificate Profile Name*, *Endpoint*.
4. Firma localmente con `signtool` + metadata de Azure, o en GitHub Actions con la acción oficial `azure/trusted-signing-action` usando secretos (`AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET`, `AZURE_TENANT_ID`).
5. Comando local de referencia (adaptar IDs):

```powershell
signtool sign /fd SHA256 /td SHA256 /tr http://timestamp.digicert.com ^
  /dlib "C:\Program Files (x86)\Microsoft SDKs\Azure\AzCodeSigning\microsoft.azure.codesigning.dll" ^
  /dmdf metadata.json CozmoCompanionSetup.exe
```

## Ruta B: certificado OV comercial (~200–400 USD/año)

DigiCert / Sectigo / SSL.com emiten certificados OV de code signing (desde 2023 van en token HSM o nube). Tras la validación:

```powershell
.\installer\sign-exe.ps1 -Thumbprint TU-THUMBPRINT
```

## Ruta C: autofirmado (gratis, solo integridad)

```powershell
$cert = New-SelfSignedCertificate -Type CodeSigningCert `
  -Subject "CN=Cozmo Companion Open Source" -KeyUsage DigitalSignature `
  -HashAlgorithm SHA256 -KeyLength 2048 -CertStoreLocation Cert:\CurrentUser\My `
  -NotAfter (Get-Date).AddYears(3)
Export-Certificate -Cert $cert -FilePath .\installer\cozmo-companion-selfsigned.cer
.\installer\sign-exe.ps1 -Thumbprint $cert.Thumbprint
```

⚠️ La clave privada queda en el almacén de certificados de **esta** máquina: expórtala a un PFX con respaldo seguro si quieres firmar en otro PC. Nunca subas el PFX al repo.

## Alternativa gratuita OSS: SignPath Foundation

[SignPath](https://signpath.io) ofrece firma gratuita para proyectos open source que califiquen; se integra vía GitHub Actions y firma con su propio certificado OV. Es la mejor ruta si no quieres pagar Azure.

## Verificar una firma

```powershell
Get-AuthenticodeSignature .\CozmoCompanionSetup.exe | Format-List Status, SignerCertificate
signtool verify /pa .\CozmoCompanionSetup.exe   # /pa exige cadena confiable (rutas A/B)
```
