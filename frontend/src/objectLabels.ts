import type { BuiltinObjectType, ObjectDetail } from "./api/objects";
import { zhCN } from "./locales/zh-CN/console";

export const BUILTIN_TYPE_LABELS: Record<BuiltinObjectType, [string, string]> = {
  timesheet_header: [zhCN.pagesObjectsPage.title4, "Timesheets"],
  expense_claim: [zhCN.pagesObjectsPage.title3, "Expense claims"],
  purchase_request: [zhCN.pagesObjectsPage.title42, "Purchase requests"],
  sales_quotation: [zhCN.pagesObjectsPage.title5, "Sales quotations"],
  sales_order: [zhCN.pagesObjectsPage.title6, "Sales orders"],
  sales_return: [zhCN.apiObjects.message6, "Sales returns"],
  invoice: [zhCN.pagesObjectsPage.message6, "Invoices"],
  payment: [zhCN.pagesObjectsPage.message7, "Payments"],
  billing_account: [zhCN.pagesObjectsPage.message8, "Billing accounts"],
  resource_booking: [zhCN.pagesObjectsPage.title7, "Resource bookings"],
};

export function detailTypeTitle(detail: ObjectDetail, text: (chinese: string, english: string) => string) {
  if (detail.entityType === "business_object") return detail.objectType;
  const { subject } = detail;
  const type = subject.entityType === "sales_order" && subject.record.order_kind === "return"
    ? "sales_return" : detail.entityType;
  return text(...BUILTIN_TYPE_LABELS[type]);
}
