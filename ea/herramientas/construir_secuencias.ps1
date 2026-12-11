param([string]$plan, [string]$modelo, [string]$estilo, [string]$salida, [string]$solo = "*")
$ErrorActionPreference = 'Stop'
$datos = Get-Content -Raw -Encoding UTF8 $plan | ConvertFrom-Json
$lineasEstilo = Get-Content -Encoding UTF8 $estilo
$repo = [System.Runtime.InteropServices.Marshal]::GetActiveObject("EA.App").Repository
if ($repo.ConnectionString -ne $modelo) {
  if (-not $repo.OpenFile($modelo)) { throw "EA no pudo abrir $modelo" }
}

$root = $repo.Models.GetAt(0)
if ($solo -eq "*") {
  for ($i = $root.Packages.Count - 1; $i -ge 0; $i--) {
    $n = $root.Packages.GetAt($i).Name
    if ($n -like "SD-*" -or $n -eq "Prueba fragmentos") { $root.Packages.DeleteAt($i, $true) }
  }
  $root.Packages.Refresh()
}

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
    if ($o.tipo -eq "InteractionFragment") { $e.Subtype = [int]$o.operador }
    $e.Update() | Out-Null
    if ($o.tipo -eq "InteractionFragment") {
      foreach ($pa in $o.particiones) {
        $particion = $e.Partitions.AddNew($pa.guarda, "")
        $particion.Size = [int]$pa.alto
      }
      $e.Update() | Out-Null
    }
    $elementos[$o.clave] = $e
  }
  $p.Elements.Refresh()

  $dia = $p.Diagrams.AddNew($d.nombre, $d.tipo)
  $dia.Update() | Out-Null
  $did = $dia.DiagramID
  $repo.Execute("UPDATE t_diagram SET StyleEx='" + $lineasEstilo[0] + "', PDATA='" + $lineasEstilo[1] + "' WHERE Diagram_ID=$did") | Out-Null
  foreach ($o in $d.objetos) {
    $obj = $dia.DiagramObjects.AddNew("l=$($o.l);r=$($o.r);t=$($o.t);b=$($o.b);", "")
    $obj.ElementID = $elementos[$o.clave].ElementID
    $obj.Update() | Out-Null
  }

  $seq = 0
  foreach ($c in $d.conectores) {
    $seq++
    $con = $elementos[$c.de].Connectors.AddNew($c.nombre, $c.tipo)
    $con.SupplierID = $elementos[$c.a].ElementID
    $con.SequenceNo = $seq
    $con.DiagramID = $did
    $con.Update() | Out-Null
    $p5 = $c.pdata5.Replace("'", "''")
    $repo.Execute("UPDATE t_connector SET PDATA1='" + $c.pdata1 + "', PDATA2='retval=void;', PDATA3='Call', PDATA4='" + $c.pdata4 + "', PDATA5='" + $p5 + "', StateFlags='" + $c.banderas + "' WHERE Connector_ID=" + $con.ConnectorID) | Out-Null
  }

  $repo.ReloadDiagram($did)
  $dia = $repo.GetDiagramByID($did)
  $png = Join-Path $salida $d.archivo
  if (-not $repo.GetProjectInterface().PutDiagramImageToFile($dia.DiagramGUID, $png, 1)) { throw "no se exporto $png" }

  $base = Join-Path $salida ([IO.Path]::GetFileNameWithoutExtension($d.archivo))
  $repo.SQLQuery("SELECT o.Object_ID, o.Name, o.Object_Type, o.NType, o.ea_guid, d.RectLeft, d.RectRight, d.RectTop, d.RectBottom FROM t_object o INNER JOIN t_diagramobjects d ON d.Object_ID = o.Object_ID WHERE d.Diagram_ID = $did") | Set-Content -Encoding UTF8 "$base-objetos.xml"
  $repo.SQLQuery("SELECT x.Client, x.Description FROM t_xref x INNER JOIN t_object o ON o.ea_guid = x.Client WHERE x.Name = 'Partitions' AND o.Package_ID = $($p.PackageID)") | Set-Content -Encoding UTF8 "$base-particiones.xml"
  $repo.SQLQuery("SELECT c.Connector_ID, c.SeqNo, c.Name, c.Start_Object_ID, c.End_Object_ID, c.PDATA4, c.PDATA5 FROM t_connector c WHERE c.DiagramID = $did") | Set-Content -Encoding UTF8 "$base-mensajes.xml"
  "exportado $($d.archivo) diagrama $did objetos $($d.objetos.Count) mensajes $($d.conectores.Count)"
}
