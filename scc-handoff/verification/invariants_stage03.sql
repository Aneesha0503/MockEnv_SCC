SELECT 'time_approval_over' AS violation,a.id FROM wfm.time_approvals a JOIN wfm.time_entries e ON e.id=a.time_entry_id WHERE a.approved_hours>e.hours OR a.approved_on<e.work_on;
SELECT 'assignment_date' AS violation,e.id FROM wfm.time_entries e JOIN wfm.assignments a ON a.id=e.assignment_id WHERE e.work_on<a.starts_on OR e.work_on>a.ends_on;
SELECT 'resource_daily_over' AS violation,a.resource_id,e.work_on FROM wfm.time_entries e JOIN wfm.assignments a ON a.id=e.assignment_id GROUP BY a.resource_id,e.work_on HAVING SUM(e.hours)>24;
