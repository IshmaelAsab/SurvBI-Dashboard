# Opens the master documentation in Word, updates every field (TOC, list of figures, list of tables,
# SEQ captions, page numbers), saves the .docx and exports the PDF next to it.
param(
    [string]$Docx = (Join-Path $PSScriptRoot "..\SurvivalSolution_Master_Documentation.docx")
)
$Docx = (Resolve-Path $Docx).Path
$Pdf = [System.IO.Path]::ChangeExtension($Docx, ".pdf")

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($Docx, $false, $false)
    # two passes: captions/page numbers first, then the tables of contents that depend on them
    $doc.Fields.Update() | Out-Null
    foreach ($t in $doc.TablesOfContents) { $t.Update() | Out-Null }
    foreach ($t in $doc.TablesOfFigures) { $t.Update() | Out-Null }
    $doc.Repaginate()
    foreach ($t in $doc.TablesOfContents) { $t.UpdatePageNumbers() | Out-Null }
    foreach ($t in $doc.TablesOfFigures) { $t.UpdatePageNumbers() | Out-Null }
    $doc.Save()
    $doc.ExportAsFixedFormat($Pdf, 17, $false, 0, 0, 1, 1, 0, $true, $true, 1, $true, $true, $false)
    $pages = $doc.ComputeStatistics(2)
    "TOCs: $($doc.TablesOfContents.Count) (incl. figure/table lists: $($doc.TablesOfFigures.Count)); pages: $pages"
    $doc.Close($false)
    "PDF: $Pdf"
}
finally {
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}
