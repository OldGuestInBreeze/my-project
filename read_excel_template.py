import xlrd

wb = xlrd.open_workbook('05-软件测试用例说明书.xls')
print('Sheets:', wb.sheet_names)
ws = wb.sheet_by_index(0)
print('Active sheet:', ws.name)
print('Dimensions:', f'{ws.nrows} rows x {ws.ncols} cols')
print('\nFirst 15 rows:')
for i in range(min(15, ws.nrows)):
    print(f'Row {i}:', ws.row_values(i))
