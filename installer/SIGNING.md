# Firmar el ejecutable (code signing)

El exe incluido en el repo está **autofirmado** (`cozmo-companion-selfsigned.cer`,
solo integridad: prueba que el binario no cambió desde la firma, pero Windows
seguirá mostrando el aviso de editor desconocido). **Estado (2026-12-12): la
solicitud a SignPath Foundation fue RECHAZADA** — por ahora no hay firma confiable;
en Windows se recomienda `install-windows.ps1` y el EXE queda como alternativa con
el aviso de SmartScreen explicado en el README. Para que SmartScreen no
avise hacen falta una de estas rutas (Azure u OV comercial; SignPath solo si se
re-aplica más adelante):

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

## Ruta gratuita OSS: SignPath Foundation — RECHAZADA (dic 2026)

> La revisión rechazó la solicitud. Esta sección queda como archivo para una
> eventual re-aplicación; **no** describes el estado actual del binario publicado.

[SignPath Foundation](https://signpath.org/) ofrece firma gratuita a proyectos open
source que califiquen: certificado OV emitido a la fundación (la clave vive en su HSM),
sin identificación personal, a cambio de verificar que el binario salió de **este**
repo en CI y de **aprobar manualmente cada release**. El repo ya quedó listo:

- Política pública: [`docs/CODE_SIGNING.md`](../docs/CODE_SIGNING.md) (enlazada desde ambos README).
- Configuración de artefacto: [`.signpath/artifact-configuration.xml`](../.signpath/artifact-configuration.xml)
  (un solo `CozmoCompanionSetup.exe` por zip, parámetro `version`).
- Workflow: [`.github/workflows/build-and-sign.yml`](../.github/workflows/build-and-sign.yml)
  compila desde fuente en `windows-latest`, sube el artefacto y envía la solicitud a
  SignPath (con aprobación manual; espera hasta 1 h). Sin secretos configurados, el
  job compila y avisa, pero no firma.

### Lo que falta (solo el mantenedor, ~10 min)

1. **Aplicar** en <https://signpath.org/apply> (formulario con tu identidad de GitHub/email;
   nadie puede enviarlo por ti). Respuestas listas para pegar:
   - Repository URL: `https://github.com/vicorio27/cozmo-companion`
   - License: GPL-3.0 (`LICENSE` en la raíz)
   - Download/release URL: `https://github.com/vicorio27/cozmo-companion/releases`
   - Code signing policy URL: `https://github.com/vicorio27/cozmo-companion/blob/main/docs/CODE_SIGNING.md`
   - Description: "Cozmo Companion is a free, local-first companion app for the Anki Cozmo
     robot (GPL-3.0): a Spanish/English web panel (pycozmo) with local AI chat via Ollama,
     offline Vosk speech recognition, camera face memory and cube play. The signed artifact
     is the Windows setup launcher `CozmoCompanionSetup.exe`, built by GitHub Actions from
     `installer/CozmoSetup.cs` in this repository."
   - El proyecto ya cumple las condiciones: licencia OSI (GPL-3.0), mantenido (commits
     recientes), ya publicado (Release v1.4.0), funcionalidad documentada en el README,
     sin malware ni componentes propietarios (solo librerías del sistema Windows).
2. **Escuchar a los revisores** por email si preguntan algo. Al aprobar, SignPath envía
   invitación a una organización OSS en app.signpath.io: acéptala y activa **MFA**.
3. **Configurar en SignPath** (o confirmar lo que deje la fundación):
   - Trusted build system: **GitHub.com** vinculado al proyecto.
   - Proyecto: slug `cozmo-companion`, Repository URL `https://github.com/vicorio27/cozmo-companion`.
   - Artifact configuration: pegar `.signpath/artifact-configuration.xml`, slug `windows-exe`, marcarla **default**.
   - Signing policy: slug `release-signing`, certificado de **SignPath Foundation**,
     aprobación **manual**, origen verificado contra GitHub (repo + rama `main`/tags `v*`).
   - CI user (p. ej. `github-actions`) como **Submitter** de esa policy; copiar su API token.
4. **Configurar en GitHub** (repo → Settings → Secrets and variables → Actions):

   | Tipo | Nombre | Valor |
   |---|---|---|
   | Secret | `SIGNPATH_API_TOKEN` | Token API del CI user |
   | Variable | `SIGNPATH_ORGANIZATION_ID` | ID de tu organización SignPath |
   | Variable (opcional) | `SIGNPATH_PROJECT_SLUG` | `cozmo-companion` (default del workflow) |
   | Variable (opcional) | `SIGNPATH_SIGNING_POLICY_SLUG` | `release-signing` (default del workflow) |
   | Variable (opcional) | `SIGNPATH_ARTIFACT_CONFIGURATION_SLUG` | `windows-exe` (default del workflow) |

5. **Primer release firmado:** pushea un tag `v*` (o ejecuta el workflow a mano en
   Actions) → el job envía la solicitud → **aprobala en app.signpath.io** dentro de la
   hora de espera → el workflow descarga el EXE firmado, lo sube como artefacto y, si fue
   un tag, lo adjunta a la Release. Verificá con `signtool verify /pa`.
6. **Página de la Release:** pegá este párrafo en la descripción de la release (los
   términos lo exigen también en la página de descarga):
   "Code signing policy: https://github.com/vicorio27/cozmo-companion/blob/main/docs/CODE_SIGNING.md — Free code signing provided by SignPath.io, certificate by SignPath Foundation."

## Verificar una firma

```powershell
Get-AuthenticodeSignature .\CozmoCompanionSetup.exe | Format-List Status, SignerCertificate
signtool verify /pa .\CozmoCompanionSetup.exe   # /pa exige cadena confiable (rutas A/B)
```
