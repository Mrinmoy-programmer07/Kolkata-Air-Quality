# Step 5b: add two PivotTables to the Excel summary. Needs Excel on Windows.
# Usage: powershell -ExecutionPolicy Bypass -File scripts/04_add_pivots.ps1
$ErrorActionPreference = "Stop"
$path = Join-Path (Split-Path $PSScriptRoot) "excel\kolkata_air_quality.xlsx"
$excel = New-Object -ComObject Excel.Application
try {
    $excel.DisplayAlerts = $false
    $book = $excel.Workbooks.Open($path)
    foreach ($old in @($book.Worksheets | Where-Object { $_.Name -eq "Pivots" })) { $old.Delete() }  # safe to run again
    $data = $book.Worksheets.Item("Data")
    $sheet = $book.Worksheets.Add([Type]::Missing, $book.Worksheets.Item("Summary"))
    $sheet.Name = "Pivots"
    $sheet.Cells.Font.Name = "Arial"
    $sheet.Cells.Font.Size = 10

    # xlDatabase = 1, xlRowField = 1, xlColumnField = 2, xlAverage = -4106, xlSum = -4157
    $cache = $book.PivotCaches().Create(1, "Data!" + $data.UsedRange.Address($true, $true, -4150))
    $sheet.Range("A1").Value2 = "Average PM2.5 by station and year, all days with data (2026 stops at 15 December)"
    $average = $cache.CreatePivotTable($sheet.Range("A3"), "PM25ByYear")
    $average.PivotFields("Station").Orientation = 1
    $average.PivotFields("Year").Orientation = 2
    $field = $average.AddDataField($average.PivotFields("PM2.5"), "Average PM2.5", -4106)
    $field.NumberFormat = "0.0"

    $sheet.Range("A16").Value2 = "Days over the limit, by station and year"
    $overLimit = $cache.CreatePivotTable($sheet.Range("A18"), "DaysOverLimit")
    $overLimit.PivotFields("Station").Orientation = 1
    $overLimit.PivotFields("Year").Orientation = 2
    $null = $overLimit.AddDataField($overLimit.PivotFields("Over limit"), "Days over limit", -4157)

    $sheet.Range("A1").Font.Bold = $true
    $sheet.Range("A16").Font.Bold = $true
    $book.Worksheets.Item("Summary").Activate()
    $excel.CalculateFull()
    $book.RemovePersonalInformation = $true  # leave the author's name out of the file
    $book.Save()
    Write-Output "Added $($sheet.PivotTables().Count) PivotTables"
}
finally {
    if ($book) { $book.Close($false) }
    $excel.Quit()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($excel)
}
