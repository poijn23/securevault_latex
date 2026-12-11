param([string]$plan, [string]$modelo, [string]$estilo, [string]$salida, [string]$solo = "*")
$ErrorActionPreference = 'Stop'
$datos = Get-Content -Raw -Encoding UTF8 $plan | ConvertFrom-Json
$lineasEstilo = Get-Content -Encoding UTF8 $estilo
$ea = [System.Runtime.InteropServices.Marshal]::GetActiveObject("EA.App")
$repo = $ea.Repository
if ($repo.ConnectionString -ne $modelo) {
  if (-not $repo.OpenFile($modelo)) { throw "EA no pudo abrir $modelo" }
}

function Invoke-Sql([string]$sql) {
  $repo.Execute($sql) | Out-Null
}

$root = $repo.Models.GetAt(0)
if ($root.Name -ne "SecureVault") { $root.Name = "SecureVault"; $root.Update() }

foreach ($d in $datos.diagramas) {
  if ($d.archivo -notlike $solo) { continue }
  for ($i = $root.Packages.Count - 1; $i -ge 0; $i--) {
    if ($root.Packages.GetAt($i).Name -eq $d.paquete) { $root.Packages.DeleteAt($i, $true) }
  }
  $root.Packages.Refresh()
  $p = $root.Packages.AddNew($d.paquete, "Package")
  $p.Update() | Out-Null
  $root.Packages.Refresh()

  $elementos = @{}
  foreach ($o in $d.objetos) {
    $e = $p.Elements.AddNew($o.nombre, $o.tipo)
    if ($o.estereotipo) { $e.Stereotype = $o.estereotipo }
    $e.Update() | Out-Null
    if ($o.padre) {
      $e.ParentID = $elementos[$o.padre].ElementID
      $e.Update() | Out-Null
    }
    $elementos[$o.clave] = $e
  }
  $p.Elements.Refresh()

  $dia = $p.Diagrams.AddNew($d.nombre, $d.tipo)
  $dia.Update() | Out-Null
  $did = $dia.DiagramID
  if ($d.estilo) {
    Invoke-Sql ("UPDATE t_diagram SET StyleEx='" + $lineasEstilo[0] + "', PDATA='" + $lineasEstilo[1] + "' WHERE Diagram_ID=$did")
  }
  foreach ($o in $d.objetos) {
    $obj = $dia.DiagramObjects.AddNew("l=$($o.l);r=$($o.r);t=$($o.t);b=$($o.b);", "")
    $obj.ElementID = $elementos[$o.clave].ElementID
    $obj.Update() | Out-Null
  }

  $seq = 0
  $rutas = @()
  foreach ($c in $d.conectores) {
    $seq++
    $nombre = ""
    if ($c.nombre) { $nombre = $c.nombre }
    $con = $elementos[$c.de].Connectors.AddNew($nombre, $c.tipo)
    $con.SupplierID = $elementos[$c.a].ElementID
    if ($c.subtipo) { $con.Subtype = $c.subtipo }
    if ($c.estereotipo) { $con.Stereotype = $c.estereotipo }
    if ($c.direccion) { $con.Direction = $c.direccion }
    if ($d.tipo -eq "Sequence") {
      $con.SequenceNo = $seq
      $con.DiagramID = $did
    }
    $con.Update() | Out-Null
    if ($d.tipo -eq "Sequence") {
      $p5 = $c.pdata5.Replace("'", "''")
      Invoke-Sql ("UPDATE t_connector SET PDATA1='" + $c.pdata1 + "', PDATA2='retval=void;', PDATA3='Call', PDATA4='" + $c.pdata4 + "', PDATA5='" + $p5 + "', StateFlags='" + $c.banderas + "' WHERE Connector_ID=" + $con.ConnectorID)
    }
    if ($c.ruta -or $c.geometria) { $rutas += , @($con.ConnectorID, $c.ruta, $c.geometria) }
  }

  if ($rutas.Count -gt 0) {
    $repo.ReloadDiagram($did)
    $dia = $repo.GetDiagramByID($did)
    $dia.DiagramLinks.Refresh()
    foreach ($r in $rutas) {
      $enlace = $null
      foreach ($dl in $dia.DiagramLinks) { if ($dl.ConnectorID -eq $r[0]) { $enlace = $dl } }
      if (-not $enlace) {
        $enlace = $dia.DiagramLinks.AddNew("", "")
        $enlace.ConnectorID = $r[0]
      }
      if ($r[1]) {
        $enlace.Path = $r[1]
        $enlace.Style = "Mode=3;Color=-1;LWidth=0;"
      }
      if ($r[2]) { $enlace.Geometry = $r[2] }
      $enlace.Update() | Out-Null
    }
  }

  $repo.ReloadDiagram($did)
  $dia = $repo.GetDiagramByID($did)
  $png = Join-Path $salida $d.archivo
  if (-not $repo.GetProjectInterface().PutDiagramImageToFile($dia.DiagramGUID, $png, 1)) { throw "no se exporto $png" }
  "exportado $($d.archivo) diagrama $did objetos $($d.objetos.Count) conectores $($d.conectores.Count)"
}
