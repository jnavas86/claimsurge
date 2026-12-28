metadata description = 'Keeps a free-plan web app awake: an Application Insights availability test visits it every 5 minutes, and keeps its results in a Log Analytics workspace.'

@description('Ends each resource name, to make it unique.')
param suffix string
param location string = resourceGroup().location
param tags object = {}
@description('The address to visit. A visitor who isn\'t signed in is redirected to sign-in, which is the answer the test expects.')
param url string

// Both take data only with Microsoft Entra sign-in: nothing here uses a key or a connection string.
resource workspace 'Microsoft.OperationalInsights/workspaces@2025-07-01' = {
  name: 'log-claimsurge-${suffix}'
  location: location
  tags: tags
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
    features: { disableLocalAuth: true }
  }
}

resource insights 'Microsoft.Insights/components@2020-02-02' = {
  name: 'appi-claimsurge-${suffix}'
  location: location
  tags: tags
  kind: 'web'
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: workspace.id
    DisableLocalAuth: true
  }
}

var testName = 'keep-awake-claimsurge-${suffix}'

// A standard test, billed per visit: https://learn.microsoft.com/azure/azure-monitor/app/availability
resource visit 'Microsoft.Insights/webtests@2022-06-15' = {
  name: testName
  location: location
  tags: union(tags, { 'hidden-link:${insights.id}': 'Resource' }) // ties the test to its Application Insights
  kind: 'standard'
  properties: {
    SyntheticMonitorId: testName
    Name: testName
    Enabled: true
    Kind: 'standard'
    Frequency: 300
    Locations: [{ Id: 'us-ca-sjc-azr' }] // one location, West US
    Timeout: 120 // a sleeping app takes about 40 seconds to answer
    RetryEnabled: false // a retry is one more visit to pay for
    Request: {
      RequestUrl: url
      HttpVerb: 'GET'
      FollowRedirects: false // the redirect to sign-in is the answer, so sign-in stays as it is
      ParseDependentRequests: false
    }
    ValidationRules: {
      ExpectedHttpStatusCode: 302
      SSLCheck: false
    }
  }
}

output testName string = visit.name
