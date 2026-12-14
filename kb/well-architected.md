# Well-Architected reference (verified IDs for this workload)

Use these IDs when a finding matches. If a finding matches none of them and you
are not sure of the exact ID, name the pillar and question (e.g. "Reliability / REL09")
instead of guessing a best-practice number.

| Topic | Best practice | Link |
| --- | --- | --- |
| IAM permissions broader than the component needs (wildcard actions or resources) | SEC03-BP01 Grant least privilege access in workload components (current framework; numbered SEC03-BP02 "Grant least privilege access" in the 2024 framework) | https://docs.aws.amazon.com/wellarchitected/latest/framework/sec03-bp01.html |
| Capacity fixed by hand instead of scaling with demand (provisioned throughput, static sizing for a spiky workload) | REL07-BP01 Use automation when obtaining or scaling resources | https://docs.aws.amazon.com/wellarchitected/latest/framework/rel_adapt_to_changes_autoscale_adapt.html |
| Designing to adapt to changes in demand, load testing | REL07 Design your workload to adapt to changes in demand | https://docs.aws.amazon.com/wellarchitected/latest/framework/rel07.html |
