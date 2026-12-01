/*
 * Copyright © 2021 J. Steven Perry
 * All rights reserved.
 */

package com.jstevenperry.sportsnet.nfl.service.plugins;

import com.jstevenperry.sportsnet.framework.model.TeamCoordinate;
import com.jstevenperry.sportsnet.framework.persistence.SeasonDataDao;
import com.jstevenperry.sportsnet.framework.service.AbstractNetworkRunnerPlugin;
import com.jstevenperry.sportsnet.nfl.config.NflNetworkUtils;
import com.jstevenperry.sportsnet.nfl.model.NflSeasonData;

import java.util.Map;

public abstract class AbstractNflTournamentRunnerPlugin extends AbstractNetworkRunnerPlugin<NflSeasonData> {
    public AbstractNflTournamentRunnerPlugin(final SeasonDataDao<NflSeasonData> seasonDataDao) {
        super(seasonDataDao);
    }

    @Override
    public String getTournamentResultsTemplateFileName() {
        return "/playoff-results-template.csv";
    }

    @Override
    public String getNetworkType() {
        return NflNetworkUtils.NETWORK_TYPE;
    }

    @Override
    public String getTournamentTemplateFileName() {
        return "/playoff-matchups-template-nfl.txt";
    }

    /**
     * Subclasses that implement NetworkRunnerPluginOutputType.BRACKET need to implement this
     * method so the framework can compute the brackets correctly.
     */
    @Override
    public Map<TeamCoordinate, NflSeasonData> buildTeamCoordinateSeasonDataMap() {
        throw new UnsupportedOperationException("buildTeamCoordinateSeasonDataMap(): Method should be implemented by subclass!");
    }

}
