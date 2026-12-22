Version: 19.0.0.1
** Fixed: Resolved the issue that occurred when changing the Multi UOM in POS.

Version: 19.0.0.2
** Fixed: When Click On UOM Button that time traceback raise.

Version: 19.0.0.3
** Fixed: When we assign multiple UoMs to a single product with different variants, all UoMs are displayed in the POS order line.

18/12/2025 | 19.0.0.4
=>Fixed the issue of the module where the multi uom and qty where not passed into the picking and invoice lines as per in pos order line.

29/12/2025 | 19.0.0.5
=> Fixed Indentation issue.

06/02/2025 | 19.0.0.6
=> fixed issue in pivot view secondary uom data is not display so update.

17/2/2026 | 19.0.0.7
-> Fixed issue related to picking qty and unit , journal items cost and on hand qty issue.

27/3/2026 | 19.0.0.8
-> Fixed the issue where POS orders with custom UoM created invoices with incorrect quantities and totals (v/s converted units).

13/04/2026 | 19.0.0.9
-> Fixed the issue where POS orders with custom UoM created pickings with incorrect quantities. Also resolved a duplication bug in stock move creation.

15/04/2026 | 19.0.1.0
-> Fixed Lot/Serial tracking validation issues, synchronized backend UOM consistency for `second_uom_id` as "Base Unit", and resolved critical price mismatches in invoices for custom units.

22/07/2026 | 19.0.1.1
Fixed the issue by removing the Secondary UoM and Custom Quantity fields, as these fields are not displayed in the other module versions. 