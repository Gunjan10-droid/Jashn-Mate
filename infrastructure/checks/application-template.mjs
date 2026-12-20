import { readFileSync } from "node:fs";

const template = readFileSync(process.argv[2] ?? new URL("../template.yaml", import.meta.url), "utf8");
const expected = {
  EventApi: "AWS::Serverless::HttpApi",
  EventsTable: "AWS::DynamoDB::Table",
  WorkspaceTable: "AWS::DynamoDB::Table",
  ExtractionJobsTable: "AWS::DynamoDB::Table",
  InvitationsBucket: "AWS::S3::Bucket",
  ExtractionWorkflow: "AWS::Serverless::StateMachine",
  EventsFunction: "AWS::Serverless::Function",
  AssistantFunction: "AWS::Serverless::Function",
  ProfileFunction: "AWS::Serverless::Function",
  SantaFunction: "AWS::Serverless::Function",
  NotificationDispatch: "AWS::Serverless::Function",
};
if (!/^Transform: AWS::Serverless-2016-10-31\s*$/m.test(template)
  || /AWS::IAM::OIDCProvider|^  (?:DeploymentArtifacts|GitHubDeployRole|CloudFormationExecutionRole):/m.test(template)) {
  throw new Error("The application deployment must use the workspace SAM template, without bootstrap resources.");
}
const resources = template.split(/^Resources:\s*$/m)[1]?.split(/^\S/m)[0] ?? "";
const entries = new Map([...resources.matchAll(/^  (\w+):[ \t]*\r?\n((?:^ {4,}.*\r?\n|^\s*\r?\n)*)/gm)]
  .map(([, id, body]) => [id, body.match(/^    Type:\s*(\S+)/m)?.[1]]));
for (const [logicalId, type] of Object.entries(expected)) {
  if (entries.get(logicalId) !== type) throw new Error("Missing " + logicalId + " (" + type + ").");
}
console.log("Workspace SAM template contract verified.");
